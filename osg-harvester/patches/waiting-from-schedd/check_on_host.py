"""Check the waiting-from-schedd patch on osgsub01 before it is installed.

Runs a copy of the installed package with the patched files over it (the
directory in PYTHONPATH) against the live schedd and database, reading only,
with the logs in a directory of its own. Each case gives the adjuster a
database count and prints how many workers it would submit.

  python check_on_host.py <log directory> <waitingWorkersConstraint>
"""

import copy
import subprocess
import sys

from pandacommon.pandalogger import logger_config

logger_config.daemon["logdir"] = sys.argv[1]
CONSTRAINT = sys.argv[2]
QUEUE = "BNL_OSG_PanDA_1"

import pandaharvester
from pandaharvester.harvesterbody import worker_adjuster
from pandaharvester.harvestercore.queue_config_mapper import QueueConfigMapper
from pandaharvester.harvestermisc import htcondor_utils

print("package:", pandaharvester.__file__)
mapper = QueueConfigMapper()
mapper.load_data()
queue_config = mapper.get_queue(QUEUE)
base_monitor = copy.deepcopy(queue_config.monitor)
print("site:", queue_config.siteName, " limit:", queue_config.nQueueLimitWorker, " monitor:", base_monitor)


def condor_q():
    out = subprocess.run(
        ["condor_q", "-allusers", "-constraint", 'JobStatus == 1 && harvesterID =?= "BNL_osg_harvester_1" && (' + CONSTRAINT + ")", "-af", "ClusterId"],
        capture_output=True, text=True, check=True)
    return len(out.stdout.split())


def would_submit(n_queue, monitor):
    queue_config.monitor = monitor
    mapper_queues = worker_adjuster.WorkerAdjuster(mapper)
    mapper_queues.queue_configMapper = type("Fixed", (), {"get_queue": lambda s, *a, **k: queue_config, "get_all_queues": mapper.get_all_queues})()
    counts = {"nReady": 0, "nRunning": 300, "nQueue": n_queue, "nNewWorkers": 0}
    static = {QUEUE: {"ANY": {"ANY": {"ANY": dict(counts), "PR": dict(counts)}}}}
    result = mapper_queues.define_num_workers(static, queue_config.siteName)
    return None if result is None else result[QUEUE]["managed"]["ANY"]["PR"]["nNewWorkers"]


with_count = dict(base_monitor, waitingWorkersConstraint=CONSTRAINT)
before = condor_q()
print(f"condor_q counts {before} waiting")
print("today's fault, database 1043, count off:", would_submit(1043, base_monitor), "(expected 0)")
print("today's fault, database 1043, count on :", would_submit(1043, with_count), f"(expected about {max(600 - before, 0)})")
print("database 0, count on                   :", would_submit(0, with_count), f"(expected about {max(600 - before, 0)}: no over-submission)")
none_waiting = dict(base_monitor, waitingWorkersConstraint="(" + CONSTRAINT + ") && ClusterId < 0")
print("nothing waiting, database 1043, count on:", would_submit(1043, none_waiting), "(expected 300, the most in one cycle)")
bad = dict(base_monitor, waitingWorkersConstraint="this is ( not an expression")
print("unreadable constraint, database 590     :", would_submit(590, bad), "(expected 10, from the database)")


def fail(*args, **kwargs):
    raise RuntimeError("schedd down")


htcondor_utils.CondorJobQuery.count_waiting_jobs = fail
print("schedd not answering, database 590      :", would_submit(590, with_count), "(expected 10, from the database)")
