"""Authenticated release and permit vectors, using deterministic keys for tests."""
from dataclasses import replace
from hashlib import sha256
import hmac
from unittest import TestCase

from benchmarks.prp_recovery_grid import initial, BACKUP, EDGE, PRIMARY
from src.prp_authority import LocalRepair, preauthorize, recover_exact, Tip
from src.prp_recovery_wire import (Kind, Message, Channel, encode, decode, LABEL,
    issue_arm, accept_arm, request_retirement, acknowledge_retirement, complete)
from src.prp_release import Policy


KEY = bytes(range(32))
VECTOR = Message(Kind.NEW_FORWARDING, Tip("blue", 2, 3, "ab"*32), 4, 5,
                 "delivery", "writer", "x", PRIMARY, BACKUP)


def topology():
    routes = [("writer", "ingress"), ("ingress", "writer"),
              ("delivery", "writer"), ("drain", "writer")]
    keys = {route: sha256(("/".join(route)).encode()).digest() for route in routes}
    return {name: Channel(name, {r:k for r,k in keys.items() if name in r})
            for name in ("writer", "ingress", "delivery", "drain")}


class Wire(TestCase):
    def test_vector(self):
        from pathlib import Path
        expected = bytes.fromhex((Path(__file__).resolve().parents[1] /
                                  "verification/prp_recovery_vector.hex").read_text())
        import xml.etree.ElementTree as ET
        xml = ET.parse(Path(__file__).resolve().parents[1] / "draft/draft-kapiyoldas-prp-03.xml")
        artwork = xml.find(".//artwork[@name='recovery-record-vector']")
        self.assertEqual(bytes.fromhex(artwork.text), expected)
        self.assertEqual(encode(VECTOR, KEY), expected)
        self.assertEqual(decode(expected, KEY), VECTOR)

    def test_grid_vectors(self):
        from pathlib import Path
        from src.prp_recovery_wire import MAX_UINT
        grid = (Path(__file__).resolve().parents[1] /
                "verification/prp_recovery_grid.hex").read_text().splitlines()
        self.assertEqual(len(grid), 14)
        i = 0
        for n in (1, MAX_UINT):
            for kind in Kind:
                m = replace(VECTOR, kind=kind, scope=replace(VECTOR.scope, epoch=n, pairs=n),
                            generation=n, barrier=0 if kind == Kind.ARM else n)
                self.assertEqual(encode(m, KEY).hex(), grid[i])
                self.assertEqual(decode(bytes.fromhex(grid[i]), KEY), m)
                i += 1

    def test_single_bit_corruption(self):
        frame = encode(VECTOR, KEY)
        for index in range(len(frame)):
            corrupt = frame[:index] + bytes([frame[index] ^ 1]) + frame[index+1:]
            with self.assertRaises(ValueError):
                decode(corrupt, KEY)

    def test_authenticated_bad_encoding(self):
        valid = encode(VECTOR, KEY)[:-32]
        for data in (valid[:4]+b"\x02"+valid[5:], valid[:5]+b"\xff"+valid[6:],
                     valid[:6]+b"\x00\x00"+valid[8:], valid+b"x",
                     valid[:72]+b"\x00"+valid[73:],
                     valid[:73]+b"\xff"+valid[74:]):
            with self.assertRaises(ValueError):
                decode(data+hmac.digest(KEY, LABEL+data, "sha256"), KEY)
        for frame in (b"", b"x"*4097, encode(VECTOR, KEY)[:-1]):
            with self.assertRaises(ValueError):
                decode(frame, KEY)

    def test_noncanonical_fields(self):
        for invalid in (replace(VECTOR, generation=True), replace(VECTOR, barrier=0),
                        replace(VECTOR, sender="some peer"), replace(VECTOR, flow="a"*65),
                        replace(VECTOR, scope=replace(VECTOR.scope, epoch=0)),
                        replace(VECTOR, scope=replace(VECTOR.scope, pairs=-1)),
                        replace(VECTOR, scope=replace(VECTOR.scope, digest="AB"*32)),
                        replace(VECTOR, kind=1), replace(VECTOR, kind=Kind.ARM),
                        replace(VECTOR, target=PRIMARY), replace(VECTOR, target=("a","d","e")),
                        replace(VECTOR, target=("a","e","a","d"))):
            with self.assertRaises(ValueError):
                encode(invalid, KEY)

    def test_channel_role_and_direction(self):
        c = topology()
        frame = c["delivery"].send(replace(VECTOR, sender="delivery", receiver="writer"))
        with self.assertRaises(ValueError):
            c["writer"].receive("drain", frame)
        with self.assertRaises(ValueError):
            c["delivery"].receive("writer", frame)
        with self.assertRaises(ValueError):
            Channel("writer", {("writer","a"):KEY, ("a","writer"):KEY})


class AuthenticatedRecovery(TestCase):
    def run_case(self, keep):
        links, s = initial(60, 50, 0)
        c = topology()
        writer, ingress = c["writer"], c["ingress"]
        p = preauthorize(s, "x", BACKUP)
        slot = LocalRepair("blue", 1, "x")
        request = issue_arm(s, writer, "ingress", p)
        accept_arm(slot, ingress, "writer", request)
        if not keep:
            self.assertEqual(slot.trigger(EDGE), BACKUP)
        else:
            slot = slot.restart()
        receipt = acknowledge_retirement(slot, ingress, "writer",
                                          request_retirement(s, writer, "ingress", "x", 9))
        with self.assertRaises(ValueError):
            accept_arm(slot, ingress, "writer", request)
        first, second = ((Kind.PRIMARY_FORWARDING, Kind.TARGET_QUIESCENT) if keep else
                         (Kind.NEW_FORWARDING, Kind.OLD_QUIESCENT))
        scope = s.witness.current
        messages = [Message(kind, scope, 1, 9, name, "writer", "x", PRIMARY, BACKUP)
                    for kind,name in [(first,"delivery"), (second,"drain")]]
        packets = [(m.sender, c[m.sender].send(m)) for m in messages]
        policy = Policy("ingress", "delivery", "drain")

        def finish(observations=packets, retired=receipt, barrier=9):
            complete(s, writer, policy, "x", retired, observations, barrier=barrier, keep=keep)

        for bad in (packets[:1], packets*2, [("delivery", packets[1][1]), packets[0]]):
            with self.assertRaises(ValueError):
                finish(bad)
        with self.assertRaises(ValueError):
            finish(barrier=10)
        with self.assertRaises(ValueError):
            finish(retired=request)
        for changes in (dict(barrier=8), dict(kind=second), dict(generation=2),
                        dict(scope=replace(scope, pairs=scope.pairs+1)),
                        dict(scope=replace(scope, epoch=2)), dict(flow="y")):
            changed = replace(messages[0], **changes)
            with self.assertRaises(ValueError):
                finish([("delivery", c["delivery"].send(changed)), packets[1]])
        self.assertEqual(s.witness.current, scope)
        finish(reversed(packets))
        self.assertEqual(s.reservations()["a","b"], 60 if keep else 0)
        self.assertEqual(s.reservations()["e","d"], 0 if keep else 60)
        with self.assertRaises(ValueError):
            finish()
        s = recover_exact(s.witness, "blue", s.export(), links, 2)
        self.assertEqual(s.reservations()["e","d"], 0 if keep else 60)

    def test_move(self):
        self.run_case(False)

    def test_keep_primary(self):
        self.run_case(True)

    def test_partition_late_arm(self):
        links,s = initial(60,50,0)
        c = topology()
        p = preauthorize(s,"x",BACKUP)
        arm = issue_arm(s,c["writer"],"ingress",p)
        recovered = recover_exact(s.witness,"blue",s.export(),links,2)
        slot = LocalRepair("blue",1,"x")
        accept_arm(slot,c["ingress"],"writer",arm)
        self.assertEqual(slot.trigger(EDGE), BACKUP)
        self.assertEqual(recovered.reservations()["e","d"],60)
        slot.fence(2)
        with self.assertRaises(ValueError):
            accept_arm(slot,c["ingress"],"writer",arm)
        with self.assertRaises(ValueError):
            issue_arm(s,c["writer"],"ingress",p)
