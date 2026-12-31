from dataclasses import replace
from itertools import permutations
from unittest import TestCase

from benchmarks.prp_freshness import grid
from src.prp_freshness import Adjacencies, LeasedDatabase, TimedLSA, echo
from src.prp_linkstate import LSA
from src.prp_multimetric import Link


def link(a, b, at=100):
    return Link(a, b, 100, 20, 1, 0, 1500, measured_round=at)


def record(origin, seq, links, at=100, incarnation=1):
    return TimedLSA("blue", LSA(origin, seq, tuple(links), incarnation), at)


def adjacency(router, peers):
    return Adjacencies("blue", router, peers, 1, 5)


def establish(a, peer):
    probe = a.issue(peer)
    return a.receive_echo(peer, echo(probe, a.router, domain="blue", receiver=peer))


def database(router="a"):
    db = LeasedDatabase("blue", router, ("a", "b", "c"), error=1,
                        lifetime=12, metric_age=10)
    db.advance(100, synchronized=True)
    return db


class Handshake(TestCase):
    def test_request_retry_deadline_is_not_extended(self):
        a = adjacency("a", ("b",))
        a.advance(1)
        p = a.issue("b")
        a.advance(4)
        self.assertEqual(p, a.issue("b"))
        self.assertTrue(a.receive_echo("b", echo(p, "a", domain="blue", receiver="b")))
        self.assertEqual(a.live(), {"b"})
        a.advance(6)
        self.assertFalse(a.live())
        self.assertFalse(a.receive_echo("b", p))
        self.assertNotEqual(a.issue("b"), p)

    def test_expired_first_echo(self):
        a = adjacency("a", ("b",))
        p = a.issue("b")
        a.advance(5)
        self.assertFalse(a.receive_echo("b", p))
        self.assertFalse(a.live())

    def test_wrong_peer_domain_and_incarnation(self):
        a = adjacency("a", ("b", "c"))
        p = a.issue("b")
        self.assertFalse(a.receive_echo("c", p))
        self.assertFalse(a.receive_echo("b", replace(p, domain="red")))
        with self.assertRaises(ValueError):
            echo(p, "a", domain="blue", receiver="c")
        newer = Adjacencies("blue", "a", ("b",), 2, 5)
        q = newer.issue("b")
        self.assertFalse(newer.receive_echo("b", p))
        self.assertTrue(newer.receive_echo("b", q))

    def test_explicit_down_revokes_inflight_probe(self):
        a = adjacency("a", ("b",))
        p = a.issue("b")
        a.down("b")
        self.assertFalse(a.receive_echo("b", p))
        self.assertTrue(establish(a, "b"))
        a.down("b")
        self.assertFalse(a.live())

    def test_one_way_breaks_establishment_and_does_not_refresh(self):
        a, b = adjacency("a", ("b",)), adjacency("b", ("a",))
        self.assertTrue(establish(a, "b"))
        self.assertTrue(establish(b, "a"))
        # One direction now loses requests or echoes. Neither side completes
        # a new round trip, irrespective of which direction is broken.
        for t in range(1, 6):
            a.advance(t)
            b.advance(t)
            a.issue("b")
            b.issue("a")
        self.assertFalse(a.live() or b.live())


class Freshness(TestCase):
    def test_clock_grid(self):
        self.assertEqual(grid(), {
            "cases":875, "truly_fresh":420, "truly_expired":455,
            "bounded_accepted":302, "bounded_fresh_refused":420-302,
            "bounded_expired_accepted":0, "receipt_age_expired_accepted":455,
            "naive_timestamp_expired_accepted":24})

    def test_delayed_never_seen_and_duplicate(self):
        db = database()
        r = record("b",1,(link("b","a"),))
        db.advance(110, synchronized=True)
        self.assertFalse(db.receive("b",r))
        self.assertEqual(db.latest["b"],r)
        self.assertFalse(db.receive("b",r))
        self.assertNotIn("b",db.usable)
        self.assertTrue(db.receive("b",record("b",2,(link("b","a",110),),110)))

    def test_clock_loss_and_recovery_require_new_record(self):
        db = database()
        r = record("b",1,(link("b","a"),))
        self.assertTrue(db.receive("b",r))
        db.advance(101, synchronized=False)
        self.assertFalse(db.usable)
        with self.assertRaises(ValueError):
            db.receive("b",r)
        db.advance(102, synchronized=True)
        self.assertFalse(db.receive("b",r))
        newer = record("b",2,(link("b","a",102),),102)
        self.assertTrue(db.receive("b",newer))
        with self.assertRaises(ValueError):
            db.advance(101,synchronized=True)
        self.assertFalse(db.synchronized)
        self.assertFalse(db.usable)

    def test_wrong_origin_and_impossible_timestamp(self):
        db = database()
        r = record("b",1,(link("b","a"),))
        for origin,item in (("c",r),("b",replace(r,domain="red")),
                            ("b",replace(r,issued_at=103))):
            with self.assertRaises(ValueError):
                db.receive(origin,item)
        self.assertFalse(db.latest)

    def test_conflicting_record_isolates_origin_until_fenced_incarnation(self):
        db = database()
        r = record("b",1,(link("b","a"),))
        db.receive("b",r)
        with self.assertRaises(ValueError):
            db.receive("b",record("b",1,()))
        self.assertNotIn("b",db.usable)
        self.assertFalse(db.receive("b",record("b",2,(link("b","a"),))))
        self.assertTrue(db.receive("b",record("b",1,(link("b","a"),),incarnation=2)))
        self.assertFalse(db.receive("b",record("b",3,())))

    def test_all_orders_withdrawal_and_expired_replay(self):
        for order in permutations((record("b",1,(link("b","a"),)),
                                   record("b",2,()),record("b",3,(link("b","a"),)))):
            db = database()
            for r in order:
                db.receive("b",r)
            self.assertEqual(db.latest["b"].version,(1,3))
        for order in permutations((record("b",1,(link("b","a"),)),
                                   record("b",2,()),
                                   record("b",1,(link("b","a"),),incarnation=2))):
            db = database()
            for r in order:
                db.receive("b",r)
            self.assertEqual(db.latest["b"].version,(2,1))
            db.advance(110,synchronized=True)
            self.assertFalse(db.usable)
            for r in order:
                self.assertFalse(db.receive("b",r))

    def test_route_requires_reciprocal_fresh_measurements_and_local_probe(self):
        a = adjacency("a",("b",))
        db = database()
        self.assertTrue(establish(a,"b"))
        db.advertise(1,1,(link("a","b"),),a)
        db.receive("b",record("b",1,(link("b","a"),link("b","c"))))
        self.assertIsNone(db.select("c",10,1400,a))
        db.receive("c",record("c",1,(link("c","b"),)))
        self.assertEqual(db.select("c",10,1400,a).candidate.nodes,("a","b","c"))
        # The remote origin reissues old metric evidence after 8 ticks.
        db.advance(108,synchronized=True)
        a.advance(8)
        self.assertTrue(establish(a,"b"))
        self.assertTrue(db.receive("c",record("c",2,(link("c","b"),),108)))
        self.assertIsNone(db.select("c",10,1400,a))
        # A fresh record for all links restores route selection.
        db.receive("c",record("c",3,(link("c","b",108),),108))
        db.receive("b",record("b",2,(link("b","a",108),link("b","c",108)),108))
        db.advertise(2,1,(link("a","b",108),),a)
        self.assertIsNotNone(db.select("c",10,1400,a))
        a.down("b")
        self.assertIsNone(db.select("c",10,1400,a))

    def test_newer_expired_record_supersedes_fresh_version(self):
        db = database()
        db.receive("b",record("b",1,(link("b","a"),)))
        # Even an older timestamp on a higher-version record cannot restore
        # the superseded version. An incarnation change may reset issuer time.
        db.receive("b",record("b",1,(),at=85,incarnation=2))
        self.assertNotIn("b",db.usable)
        self.assertEqual(db.latest["b"].version,(2,1))

    def test_local_advertisement_needs_current_probe_and_measurement(self):
        a = adjacency("a",("b",))
        db = database()
        self.assertFalse(db.advertise(1,1,(link("a","b"),),a).lsa.links)
        establish(a,"b")
        self.assertFalse(db.advertise(2,1,(link("a","b",90),),a).lsa.links)
        self.assertEqual(db.advertise(3,1,(link("a","b"),),a).lsa.links,(link("a","b"),))

    def test_new_local_incarnation_excludes_old_local_topology(self):
        a = adjacency("a",("b",))
        db = database()
        establish(a,"b")
        db.advertise(1,1,(link("a","b"),),a)
        db.receive("b",record("b",1,(link("b","a"),)))
        self.assertIsNotNone(db.select("b",10,1400,a))
        new = Adjacencies("blue","a",("b",),2,5)
        establish(new,"b")
        self.assertIsNone(db.select("b",10,1400,new))
        db.advertise(1,2,(link("a","b"),),new)
        self.assertIsNotNone(db.select("b",10,1400,new))

    def test_topology_expiry_does_not_release_capacity(self):
        from benchmarks.prp_recovery_grid import initial, BACKUP
        from src.prp_authority import preauthorize
        _, session = initial(60,50,0)
        preauthorize(session,"x",BACKUP)
        before = session.witness.current
        a = adjacency("a",("b",))
        db = database()
        establish(a,"b")
        db.advertise(1,1,(link("a","b"),),a)
        db.receive("b",record("b",1,(link("b","a"),)))
        db.advance(110,synchronized=True)
        self.assertIsNone(db.select("b",10,1400,a))
        self.assertEqual(session.witness.current,before)
        self.assertEqual(session.reservations()["e","d"],60)
        with self.assertRaises(ValueError):
            preauthorize(session,"y",BACKUP)
