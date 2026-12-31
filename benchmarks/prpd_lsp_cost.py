"""Measure local LSP processing, excluding packet I/O, decoding and SPF."""
import platform
import statistics
import time

import cryptography

from prpd import trust, wire


def sample(operation):
    for _ in range(5):
        operation()
    samples = []
    for _ in range(101):
        start = time.process_time_ns()
        operation()
        samples.append((time.process_time_ns() - start) / 1000)
    return statistics.median(samples), sorted(samples)[95]


def main():
    key = trust.private_key(bytes([1]) * 32)  # Public draft example seed
    public = key.public_key()
    directory = trust.Directory({1: {"keys": [public.public_bytes_raw().hex()],
                                     "prefixes": ["10.0.0.0/8"]}})
    print(platform.system(), platform.machine(), platform.python_version(),
          "cryptography", cryptography.__version__)
    print("CPU microseconds per call, 5 warmups, 101 samples, nearest-rank p95")
    print("prefixes signed_bytes operation median p95")
    for count in (1, 100, 1000, 6000):
        prefixes = [(0x0A000000 + (n << 8), 24, 0, 0, ()) for n in range(count)]
        body = wire.pack_lsp(1, (1 << 32) + 1, 60, [(2, 1000, 0, 1000000, 0)], prefixes)
        signed = trust.sign(key, 65000, body)
        signature = signed[-trust.SIGNATURE:]
        decoded = wire.unpack_lsp(body)[-1]
        assert len(decoded) == count
        operations = {
            "sign": lambda: trust.sign(key, 65000, body),
            "verify": lambda: public.verify(signature, trust.signed_input(65000, body)),
            "verify_and_authorize": lambda: directory.check(65000, 1, body, signature, decoded),
        }
        for name, operation in operations.items():
            median, p95 = sample(operation)
            print(count, len(signed), name, f"{median:.1f}", f"{p95:.1f}")


if __name__ == "__main__":
    main()
