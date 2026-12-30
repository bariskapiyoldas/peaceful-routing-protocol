"""Replay a scaled instance of draft Section 5.2 on IPv4 loopback."""
import argparse
import csv
from pathlib import Path
import socket
import struct
import time

WINDOW = 100_000_000  # ns
SIZE = 1000  # UDP payload bytes, including the sequence number
GUARDS = (356, 430, 431, 460)
EARLY = 25
FIELDS = ('trial', 'guard_us', 'count', 'ideal_peak', 'received_peak',
          'background_peak', 'old_peak', 'new_peak', 'old_after_zero',
          'first_new_ns', 'max_lag_ns')


def schedule(guard):
    # One window contains 1000 payload units at the reference rate.
    start = (guard - EARLY) * WINDOW // 1000
    events = []
    def emit(label, origin, count, rate):
        for i in range(count):
            events.append((origin + (2*i+1)*WINDOW//(2*rate), label))
    emit('B', -WINDOW, 1710, 570)
    emit('O', -WINDOW, 610, 380)
    emit('N', start, 20, 400)
    emit('N', start + WINDOW//20, 180, 200)
    return sorted(events)


def peak(stamps):
    """Largest packet count in any half-open window on ordered timestamps."""
    left = high = 0
    for i, end in enumerate(stamps):
        while end - stamps[left] >= WINDOW:
            left += 1
        high = max(high, i-left+1)
    return high


def receive(events):
    clock = time.monotonic_ns
    received = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as rx, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as tx:
        rx.bind(('127.0.0.1', 0))
        tx.connect(rx.getsockname())
        rx.connect(tx.getsockname())
        rx.settimeout(1)
        origin = clock() + WINDOW + 5_000_000
        for seq, (offset, label) in enumerate(events):
            payload = struct.pack('!Ic', seq, label.encode()) + bytes(SIZE-5)
            deadline = origin + offset
            while clock() < deadline:
                pass
            tx.send(payload)
            data = rx.recv(SIZE+1)
            stamp = clock() - origin
            if data != payload:
                raise RuntimeError('missing, reordered or altered datagram')
            received.append(stamp)
    return received


def summarize(trial, guard, stamps):
    events = schedule(guard)
    ideal = [t for t, _ in events]
    if len(stamps) != len(events) or stamps != sorted(stamps):
        raise ValueError('invalid trace length or ordering')
    lags = [t-s for t,s in zip(stamps, ideal)]
    if min(lags) < 0:
        raise ValueError('receipt before scheduled send')
    groups = {k: [t for t, (_, tag) in zip(stamps, events) if tag == k]
              for k in 'BON'}
    return (trial, guard, len(stamps), peak(ideal), peak(stamps),
            *(peak(groups[k]) for k in 'BON'),
            sum(t >= 0 for t in groups['O']), groups['N'][0], max(lags))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record', type=Path, help='create a new timestamp file')
    args = parser.parse_args()
    path = args.record or Path(__file__).resolve().parents[1]/'results/window-replay.csv'
    if args.record:
        with path.open('x', newline='') as fp:
            out = csv.writer(fp, lineterminator='\n')
            for trial in range(1, 7):
                for guard in GUARDS:
                    out.writerow([trial, guard, *receive(schedule(guard))])
    with path.open(newline='') as fp:
        rows = list(csv.reader(fp))
    if [(int(r[0]), int(r[1])) for r in rows] != [
            (i,g) for i in range(1,7) for g in GUARDS]:
        raise ValueError('missing or unexpected trial')
    print(','.join(FIELDS))
    for row in rows:
        i, g, *stamps = map(int, row)
        print(*summarize(i, g, stamps), sep=',')


if __name__ == '__main__':
    main()
