#!/usr/bin/env python3
"""Return workers the monitor FIFO has lost to it, so that they are checked at once.

With monitor.fifoEnable the monitor checks workers from its FIFO every
fifoCheckInterval and the database's workers only every checkInterval. A
worker that a database pass holds when its FIFO turn comes is dropped from the
FIFO (CHANGES.md, 2026-12-26). This tool puts every active worker that has not
been touched for --minutes back in the FIFO with Harvester's own
MonitorFIFO.populate; the workers the FIFO still holds are touched every cycle
and are left alone. --dry-run counts and changes nothing.

Run on osgsub01 as atlpan with Harvester's interpreter and environment:

  set -a; . /opt/harvester/etc/sysconfig/panda_harvester_env; set +a
  /opt/harvester/bin/python recheck-lost-workers.py --minutes 20 --dry-run
"""

import argparse
import collections
import sys

from pandaharvester.harvestercore.db_proxy import DBProxy
from pandaharvester.harvestercore.fifos import MonitorFIFO


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--minutes", type=int, default=20, help="least time since the worker was last touched")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.minutes < 10:
        parser.error("--minutes below 10 could name workers the FIFO still holds")

    workers = list(DBProxy().get_active_workers(2**31, args.minutes * 60))
    counts = collections.Counter((w.computingSite, w.status, w.nativeStatus) for w in workers)
    for key, number in counts.most_common():
        print(number, *key)
    fifo = MonitorFIFO()
    if not fifo.enabled:
        print("the monitor FIFO is not enabled: nothing to do")
        return 1
    print(f"{len(workers)} workers not touched for {args.minutes} minutes; FIFO chunks before: {fifo.size()}")
    if args.dry_run or not workers:
        return 0
    fifo.populate(seconds_ago=args.minutes * 60, clear_fifo=False)
    print(f"returned to the FIFO; chunks now: {fifo.size()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
