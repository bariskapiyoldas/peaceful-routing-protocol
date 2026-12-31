"""Fixed-rate UDP probe. `echo ADDR` reflects; `send SRC DST SECONDS` prints the longest gap in ms."""
import select
import socket
import struct
import sys
import time

PORT, INTERVAL = 7777, 0.005

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
if sys.argv[1] == "echo":
    s.bind((sys.argv[2], PORT))
    while True:
        data, peer = s.recvfrom(100)
        try:
            s.sendto(data, peer)
        except OSError:
            pass
src, dst, seconds = sys.argv[2], sys.argv[3], float(sys.argv[4])
s.bind((src, 0))
s.setblocking(False)
sent, answered, n = [], set(), 0
start = time.monotonic()
while (now := time.monotonic()) < start + seconds + 0.5:
    if now < start + seconds and now >= start + n * INTERVAL:
        sent.append(now)
        try:
            s.sendto(struct.pack("!I", n), (dst, PORT))
        except OSError:
            pass  # no route: the probe counts as lost
        n += 1
    wait = max(0, min(start + n * INTERVAL - time.monotonic(), INTERVAL))
    if select.select([s], [], [], wait)[0]:
        answered.add(struct.unpack("!I", s.recv(100))[0])
# longest run of lost probes, converted to time using the real send times
worst, begin = 0.0, None
for i in range(n):
    if i in answered:
        if begin is not None:
            worst, begin = max(worst, sent[i] - sent[begin]), None
    elif begin is None:
        begin = i
if begin is not None:
    worst = max(worst, sent[n - 1] - sent[begin] + INTERVAL)
print(round(worst * 1000, 1))
