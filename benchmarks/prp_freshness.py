"""Compare origin-age bounds with receive-age and naive timestamp controls."""
from collections import Counter
from itertools import product
import json

from src.prp_freshness import LeasedDatabase, TimedLSA
from src.prp_linkstate import LSA
from src.prp_multimetric import Link


def grid():
    totals = Counter()
    validity = 12
    for error in range(3):
        for origin_error, receiver_error, delay in product(
                range(-error, error + 1), range(-error, error + 1), range(25)):
            issued = 100 + origin_error
            now = 100 + delay + receiver_error
            record = TimedLSA("blue", LSA("b", 1, (
                Link("b", "a", 100, 20, 1, 0, 1500, measured_round=issued),),
                1), issued)
            db = LeasedDatabase("blue", "a", ("a", "b"), error=error,
                                lifetime=validity, metric_age=validity)
            db.advance(now, synchronized=True)
            accepted = db.receive("b", record)
            stale = delay >= validity
            naive = now - issued < validity
            assert not (accepted and stale)
            totals["cases"] += 1
            totals["truly_fresh"] += int(not stale)
            totals["truly_expired"] += int(stale)
            totals["bounded_accepted"] += int(accepted)
            totals["bounded_fresh_refused"] += int(not stale and not accepted)
            totals["bounded_expired_accepted"] += int(stale and accepted)
            # The historical receipt-age model has no information about
            # first-delivery delay. It installs each unseen record here.
            totals["receipt_age_expired_accepted"] += int(stale)
            totals["naive_timestamp_expired_accepted"] += int(stale and naive)
    return dict(totals)


if __name__ == "__main__":
    print(json.dumps(grid(), sort_keys=True, indent=2))
