"""Check the upstream branch of the waiting-from-schedd patch away from any Harvester host.

The schedd is replaced by a table of waiting jobs per submission host, so the
check covers the host list, the fallbacks to the database's count and
report_updated_workers, which shares the host list. The count against a live
schedd is checked by check_on_host.py.

  PANDA_HOME=<dir with etc/panda/panda_harvester.cfg> python check_branch.py
"""

import json
import os
import tempfile
import time
import types

from pandaharvester.harvesterbody import worker_adjuster
from pandaharvester.harvestermonitor import htcondor_monitor

WAITING = {"LOCAL": 5, "s1,p1": 10, "s2,p2": 20, "s3,p3": 40}
CONSTRAINT = "NumJobStarts == 0"
failures = 0


class Query:
    def __init__(self, id, **kwargs):
        self.host = id

    def count_waiting_jobs(self, constraint):
        assert constraint == CONSTRAINT
        if self.host not in WAITING:
            raise RuntimeError(f"schedd {self.host} does not answer")
        return WAITING[self.host]

    def get_all(self, **kwargs):
        return {self.host: {"EnteredCurrentStatus": time.time(), "harvesterWorkerID": WAITING[self.host], "JobStatus": 1}}


htcondor_monitor.CondorJobQuery = Query


def check(name, got, expected):
    global failures
    ok = got == expected
    failures += not ok
    print("ok  " if ok else "FAIL", name, "->", got, "" if ok else f"expected {expected}")


def monitor(**config):
    return htcondor_monitor.HTCondorMonitor(**config)


def count(**config):
    try:
        return monitor(waitingWorkersConstraint=CONSTRAINT, **config).count_waiting_workers()
    except RuntimeError:
        return "raised"


tmp = tempfile.mkdtemp()
good, bad = os.path.join(tmp, "good.json"), os.path.join(tmp, "bad.json")
json.dump({"s2": {"pool": "p2"}, "s3": {"pool": "p3"}}, open(good, "w"))
open(bad, "w").write("{")

check("option absent", monitor().count_waiting_workers(), None)
check("no host configured: the local schedd", count(), 5)
check("submissionHost_list", count(submissionHost_list=["s1,p1"]), 10)
check("condorHostConfig_list", count(condorHostConfig_list=[good]), 60)
check("both, one host in each", count(submissionHost_list=["s1,p1", "s2,p2"], condorHostConfig_list=[good]), 70)
check("unreadable host file", count(submissionHost_list=["s1,p1"], condorHostConfig_list=[bad]), "raised")
check("one schedd silent", count(submissionHost_list=["s1,p1", "gone,p"]), "raised")


def updated(**config):
    return sorted(worker_id for worker_id, _ in monitor(**config).report_updated_workers(300))


check("report_updated_workers, both lists", updated(submissionHost_list=["s1,p1"], condorHostConfig_list=[good]), [10, 20, 40])
check("report_updated_workers, unreadable file skipped", updated(submissionHost_list=["s1,p1"], condorHostConfig_list=[bad, good]), [10, 20, 40])
check("report_updated_workers, no host", updated(), [])


def n_queue(plugin, n_resource_types=1):
    adjuster = worker_adjuster.WorkerAdjuster.__new__(worker_adjuster.WorkerAdjuster)
    adjuster.pluginFactory = types.SimpleNamespace(get_plugin=lambda config: plugin)
    log = types.SimpleNamespace(debug=lambda m: None, error=lambda m: None)
    return adjuster.get_n_queue(types.SimpleNamespace(monitor={}), 1043, n_resource_types, log)


check("adjuster: the schedd's count", n_queue(monitor(waitingWorkersConstraint=CONSTRAINT)), 5)
check("adjuster: nothing waiting is 0, not the database", n_queue(types.SimpleNamespace(count_waiting_workers=lambda: 0)), 0)
check("adjuster: option absent", n_queue(monitor()), 1043)
check("adjuster: plugin without the method", n_queue(types.SimpleNamespace()), 1043)
check("adjuster: schedd silent", n_queue(monitor(waitingWorkersConstraint=CONSTRAINT, submissionHost_list=["gone,p"])), 1043)
check("adjuster: two resource types", n_queue(monitor(waitingWorkersConstraint=CONSTRAINT), 2), 1043)
raise SystemExit(f"{failures} failed" if failures else 0)
