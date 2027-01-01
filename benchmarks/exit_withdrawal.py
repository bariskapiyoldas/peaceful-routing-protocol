"""Lab-only policy change at R4. The ordinary PRP engine sends the replacement."""
import json
from pathlib import Path
import re
import sys
import time

from prpd import daemon
from prpd.engine import Router


def bgp_session(output):
    counts = re.search(r"Connections established (\d+); dropped (\d+)", output)
    if not counts or "BGP state = Established" not in output:
        raise ValueError("no established BGP session with counters")
    return tuple(map(int, counts.groups()))


def run(config):
    path = Path(config).parent

    class Origin(Router):
        withdrawn = False
        generation = 0

        def _adjacency_up(self, itf, now):
            super()._adjacency_up(itf, now)
            if itf.name == "to2":
                self.generation += 1
                self.record(itf, "up")

        def _adjacency_down(self, itf, now, keep_neighbor=False):
            super()._adjacency_down(itf, now, keep_neighbor)
            if itf.name == "to2":
                self.record(itf, "down")

        def record(self, itf, action):
            with (path / "session").open("a") as stream:
                print(json.dumps([action, self.generation, itf.state, itf.routes_version,
                                  time.monotonic_ns()]), file=stream)

        def _export_table(self, itf):
            table = super()._export_table(itf)
            if self.withdrawn and itf.name == "to2":
                return tuple(entry for entry in table if entry[0] != (0x0aff0004, 32))
            return table

        def tick(self, now):
            super().tick(now)
            if not self.withdrawn and (path / "withdraw").exists():
                itf = self.interfaces["to2"]
                previous = itf.routes_version
                self.withdrawn = True
                self._export(now)
                if itf.routes_version <= previous or itf.sent_table:
                    raise RuntimeError("expected an empty replacement snapshot")
                self.record(itf, "withdraw")

    daemon.Router = Origin
    daemon.main(config)


if __name__ == "__main__":
    run(sys.argv[1])
