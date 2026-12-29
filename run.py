"""Run PRP laboratory and verification entrypoints from the repository root."""
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for directory in ('src', 'verification'):
    sys.path.insert(0, str(ROOT / directory))

if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit('Usage: python3 run.py {lab|packet_trials|verify_commit|verify_epoch|verify_recovery|verify_repair} [args...]')
    name = sys.argv[1]
    allowed = {'lab', 'packet_trials', 'verify_commit', 'verify_epoch', 'verify_recovery', 'verify_repair'}
    if name not in allowed:
        raise SystemExit(f'Unknown entrypoint: {name}')
    sys.argv = [name + '.py', *sys.argv[2:]]
    runpy.run_module(name, run_name='__main__')
