"""Check the version 2 form of the waiting-from-schedd change away from any Harvester host.

Harvester's own database (SQLite), monitor and adjuster run unchanged on a copy
of the state of a queue; only the schedd is replaced, by a table of jobs whose
constraints are evaluated with HTCondor's own ClassAd library. Two queues hold
the same workers and differ in one option: Q_SCHEDD has waitingWorkersConstraint
and Q_DB does not. Each case prints the number of pilots each queue would submit
before and after the monitor has checked every worker that was due.

  PYTHONPATH=<site-packages>/pandacommon TMPDIR=/dev/shm python check_v2_branch.py

in an environment with the branch installed. The database commits at every step,
so its folder is best in memory: about 15 seconds there, minutes on a busy disk.
"""

import datetime
import json
import logging
import os
import pathlib
import re
import sys
import tempfile
import time
import types

LIMIT, PER_CYCLE, ACTIVATED = 600, 300, 2600
QUEUES = ("Q_DB", "Q_SCHEDD")
home = pathlib.Path(tempfile.mkdtemp(prefix="harvester-v2-check-"))
(home / "etc/panda").mkdir(parents=True)
(home / "log").mkdir()

import pandaharvester  # noqa: E402

template = pathlib.Path(pandaharvester.__file__).parents[1] / "templates/panda/panda_harvester.cfg.rpmnew.template"
SETTINGS = {
    "master": {"harvester_id": "check_v2"},
    "db": {"engine": "sqlite", "database_filename": str(home / "harvester.db")},
    "qconf": {"configFile": "panda_queueconfig.json", "queueList": "\n Q_DB\n Q_SCHEDD"},
    # the [monitor] and [submitter] values of osgsub01, but for maxWorkers (1000 there): SQLite before 3.32 takes 999 values in a statement
    "monitor": {"checkInterval": 60, "maxWorkers": 500, "lockInterval": 600, "checkTimeout": 3600, "maxCheckInterval": 30},
    "submitter": {"lookupTime": 20, "lockInterval": 900, "maxNewWorkers": 2000, "jobStatsMaxAge": 90},
    "apfmon": {"active": "False"},
}


def configuration(text):
    """The template with the values of SETTINGS in place of its own."""
    out, section, skip = [], None, False
    for line in text.splitlines():
        header = re.match(r"\[(\w+)\]", line)
        if header:
            section, skip = header.group(1), False
            out += [line] + [f"{key} = {val}" for key, val in SETTINGS.get(section, {}).items()]
            continue
        key = re.match(r"(\w+)\s*=", line)
        if key:
            skip = key.group(1) in SETTINGS.get(section, {})
        if not skip:
            out.append(line)
    return "\n".join(out) + "\n"


(home / "etc/panda/panda_harvester.cfg").write_text(configuration(template.read_text()))
(home / "etc/panda/panda_common.cfg").write_text(f"[logger]\nlogdir={home}/log\nlog_level=ERROR\nrotating_policy=none\n")


def queue_config(name):
    monitor = {"module": "pandaharvester.harvestermonitor.htcondor_monitor", "name": "HTCondorMonitor", "useCondorHistoryMaxAge": 86400, "preserveUnknownWorkers": True}
    if name == "Q_SCHEDD":
        monitor["waitingWorkersConstraint"] = f'regexp("(^| )-q {name}( |$)", Args) && NumJobStarts == 0'
    return {
        "queueStatus": "online",
        "prodSourceLabel": "managed",
        "mapType": "NoJob",
        "truePilot": True,
        "maxWorkers": 10000,
        "nQueueLimitWorker": LIMIT,
        "nQueueLimitWorkerRatio": 0,
        "nQueueLimitWorkerMin": LIMIT,
        "maxNewWorkersPerCycle": PER_CYCLE,
        "submitter": {"module": "pandaharvester.harvestersubmitter.dummy_submitter", "name": "DummySubmitter", "noPilotsWhenNoActiveJobs": True},
        "workerMaker": {"module": "pandaharvester.harvesterworkermaker.simple_worker_maker", "name": "SimpleWorkerMaker"},
        "messenger": {"module": "pandaharvester.harvestermessenger.shared_file_messenger", "name": "SharedFileMessenger", "accessPoint": str(home)},
        "monitor": monitor,
        "stager": {"module": "pandaharvester.harvesterstager.dummy_stager", "name": "DummyStager"},
        "preparator": {"module": "pandaharvester.harvesterpreparator.dummy_preparator", "name": "DummyPreparator"},
        "sweeper": {"module": "pandaharvester.harvestersweeper.dummy_sweeper", "name": "DummySweeper"},
    }


(home / "etc/panda/panda_queueconfig.json").write_text(json.dumps({name: queue_config(name) for name in QUEUES}))
os.environ["PANDA_HOME"] = str(home)
os.chdir(home)

import classad2  # noqa: E402
from pandaharvester.harvesterbody import worker_adjuster  # noqa: E402
from pandaharvester.harvesterbody.monitor import Monitor  # noqa: E402
from pandaharvester.harvestercore import core_utils  # noqa: E402
from pandaharvester.harvestercore.db_proxy import DBProxy  # noqa: E402
from pandaharvester.harvestercore.db_proxy_mods.base_module import workerCheckTableName, workTableName  # noqa: E402
from pandaharvester.harvestercore.queue_config_mapper import QueueConfigMapper  # noqa: E402
from pandaharvester.harvestercore.work_spec import WorkSpec  # noqa: E402
from pandaharvester.harvestermisc import htcondor_utils  # noqa: E402
from pandaharvester.harvestermonitor import htcondor_monitor  # noqa: E402

logging.disable(logging.CRITICAL)
failures = 0


def check(name, got, expected):
    global failures
    ok = got == expected
    failures += not ok
    print("ok  " if ok else "FAIL", name, "->", got, *([] if ok else [f"expected {expected}"]), flush=True)


class Schedd:
    """Jobs in the queue and in the history; constraints are evaluated by classad2."""

    def __init__(self):
        self.jobs, self.old, self.answers = {}, {}, True

    def select(self, table, constraint):
        if not self.answers:
            raise htcondor_utils.htcondor.HTCondorException("the schedd does not answer")
        clusters = re.fullmatch(r"member\(ClusterID, \{(.*)\}\)", constraint)
        if clusters:
            return [table[int(c)] for c in clusters.group(1).split(",") if int(c) in table]
        expr = classad2.ExprTree(constraint)
        return [ad for ad in table.values() if expr.eval(classad2.ClassAd(ad)) is True]

    def query(self, constraint, projection):
        return self.select(self.jobs, constraint)

    def history(self, constraint, projection):
        return self.select(self.old, constraint)


schedds = {}


def renew_session(self, retry=3, init=False):
    self.schedd = schedds.setdefault(self.submissionHost, Schedd())
    return True


htcondor_utils.CondorClient.renew_session = renew_session
local = schedds.setdefault("LOCAL", Schedd())

db = DBProxy()
mapper = QueueConfigMapper()
db.make_tables(mapper, None)
mapper.fill_pq_table(refill_table=True)
check("queues configured", sorted(mapper.get_active_queues()), sorted(QUEUES))
monitor = Monitor(mapper, single_mode=True)
adjuster = worker_adjuster.WorkerAdjuster(mapper)
db.refresh_cache("panda_queues.json", None, {q: {"status": "online", "corecount": 1, "maxrss": 2000, "catchall": "", "capability": "score"} for q in QUEUES})

# state of a worker's job: (table, ClassAd attributes), None when neither the queue nor the history has it
JOBS = {
    "waiting": ("jobs", {"JobStatus": 1, "NumJobStarts": 0}),
    "running": ("jobs", {"JobStatus": 2, "NumJobStarts": 1, "JobStartDate": 1}),
    # running in the schedd, still submitted in the database
    "started": ("jobs", {"JobStatus": 2, "NumJobStarts": 1, "JobStartDate": 1}),
    "held": ("jobs", {"JobStatus": 5, "NumJobStarts": 0, "HoldReason": "Error from slot1: failed to transfer files"}),
    "ended": ("old", {"JobStatus": 4, "NumJobStarts": 1, "JobStartDate": 1, "ExitCode": 0}),
    "vanished": None,
}
next_id = 1


def populate(checked_ago, resource_type="SCORE", pilot_type="PR", **numbers):
    """Fill both queues with workers last checked checked_ago seconds ago, given as numbers of each job state."""
    global next_id
    for table in (workTableName, workerCheckTableName):
        db.execute(f"DELETE FROM {table}", {})
    local.jobs.clear()
    local.old.clear()
    local.answers = True
    now = core_utils.naive_utcnow()
    last = now - datetime.timedelta(seconds=checked_ago)
    rows = []
    for queue in QUEUES:
        for state, number in numbers.items():
            for _ in range(number):
                w = WorkSpec()
                w.workerID, w.batchID = next_id, f"{next_id}.0"
                w.status = WorkSpec.ST_running if state == "running" else WorkSpec.ST_submitted
                w.computingSite, w.mapType, w.submissionHost = queue, WorkSpec.MT_NoJob, "LOCAL"
                w.jobType, w.resourceType, w.pilotType, w.hasJob, w.nCore, w.minRamCount = "managed", resource_type, pilot_type, 0, 1, 2000
                w.creationTime = w.submitTime = last - datetime.timedelta(minutes=30)
                w.modificationTime = w.lastUpdate = w.checkTime = last
                w.accessPoint, w.postProcessed, w.configID = str(home), 0, mapper.get_queue(queue).configID
                rows.append(w.values_map())
                if JOBS[state]:
                    table, ad = JOBS[state]
                    ad = dict(ad, ClusterId=next_id, ProcId=0, harvesterID="check_v2", harvesterWorkerID=str(next_id), Args=f"-s {queue} -q {queue} -j managed")
                    ad["EnteredCurrentStatus"] = int(time.time()) - 60
                    getattr(local, table)[next_id] = ad
                next_id += 1
    db.executemany(f"INSERT INTO {workTableName} ({WorkSpec.column_names()}) {WorkSpec.bind_values_expression()}", rows)
    db.commit()
    monitor.reconcile_schedule()


def new_pilots():
    """Pilots each queue would submit now, by the submitter's own two calls."""
    db.refresh_cache("job_statistics.json", None, {q: {"activated": ACTIVATED} for q in QUEUES})
    result = {}
    for _ in QUEUES:
        workers, site, _ = db.get_queues_to_submit(0, "check", 0)
        numbers = adjuster.define_num_workers(workers, site)
        result[site] = sum(val["nNewWorkers"] for jt in numbers[site].values() for pt in jt.values() for val in pt.values())
        db.release_site(site, "check")
        time.sleep(0.01)
    return tuple(result[q] for q in QUEUES)


def monitor_all():
    """Check due workers until none is due, as the monitor's main loop does without its sleep."""
    start, checked = time.time(), 0
    for _ in range(50):
        number = monitor.check_due_workers("check")
        checked += number
        if not number:
            break
    db.execute(f"SELECT COUNT(*) FROM {workTableName}", {})
    (workers,) = db.cur.fetchone()
    db.commit()
    check(f"     every worker checked at least once ({checked} checks of {workers} workers, {time.time() - start:.1f} s)", checked >= workers, True)


full = min(PER_CYCLE, LIMIT)
print("\nPilots submitted per cycle, as (counted in the database, counted in the schedd)")
populate(60, waiting=600, running=321)
check("full: 600 waiting", new_pilots(), (0, 0))
populate(60, waiting=590, running=321)
check("10 short", new_pilots(), (10, 10))

pause = 8 * 3600 + 47 * 60
populate(pause, waiting=65, ended=932, running=321)
check("26 December: 932 pilots ended in a pause, before the first check", new_pilots(), (0, full))
monitor_all()
check("26 December: after the checks", new_pilots(), (full, full))

populate(120, waiting=65, vanished=535, running=321)
check("535 pilots vanished from the schedd", new_pilots(), (0, full))
monitor_all()
check("535 vanished: after the checks", new_pilots(), (0, full))
populate(3 * 3600, waiting=65, vanished=535, running=321)
db.execute(f"UPDATE {workerCheckTableName} SET firstFailTime=:t", {":t": core_utils.naive_utcnow() - datetime.timedelta(hours=2)})
db.commit()
monitor_all()
check("535 vanished for 2 h, longer than checkTimeout, with preserveUnknownWorkers", new_pilots(), (0, full))
populate(120, waiting=65, held=535, running=321)
monitor_all()
check("535 pilots held: after the checks", new_pilots(), (0, full))

populate(60, waiting=65, vanished=535, running=321)
local.answers = False
check("schedd silent: the database's number for both", new_pilots(), (0, 0))
populate(60, waiting=0, running=0)
check("empty queue", new_pilots(), (full, full))

print("\nPilots that started since the monitor's last check, with maxWorkers 2000")
for queue in QUEUES:
    mapper.get_queue(queue).maxWorkers = 2000
populate(60, waiting=520, started=80, running=700)
check("80 started, far from maxWorkers", new_pilots(), (0, 80))
populate(60, waiting=520, started=80, running=1350)
check("80 started, 1950 in all: only 50 more may exist", new_pilots(), (0, 50))
populate(60, waiting=520, started=80, running=1400)
check("80 started, 2000 in all: none", new_pilots(), (0, 0))
for queue in QUEUES:
    mapper.get_queue(queue).maxWorkers = 10000

print("\nWhich number is replaced")


def adjusted(slices, n_waiting):
    """nQueue, and what was added to nRunning, of each type after the count, with n_waiting in the schedd (an exception is raised)."""

    def count():
        if isinstance(n_waiting, Exception):
            raise n_waiting
        return n_waiting

    per_rt = {}
    for (rt, pt), n in slices.items():
        per_rt.setdefault(rt, {})[pt] = {"nQueue": n, "nRunning": 300}
    adjuster_only = worker_adjuster.WorkerAdjuster.__new__(worker_adjuster.WorkerAdjuster)
    adjuster_only.pluginFactory = types.SimpleNamespace(get_plugin=lambda conf: types.SimpleNamespace(count_waiting_workers=count))
    log = types.SimpleNamespace(debug=lambda m: None, error=lambda m: None)
    adjuster_only._set_n_queue_from_batch_system(types.SimpleNamespace(monitor={}), per_rt, "", log)
    return {(rt, pt): (val["nQueue"], val["nRunning"] - 300) for rt, pts in per_rt.items() for pt, val in pts.items()}


one, other, rc = ("ANY", "PR"), ("MCORE", "PR"), ("ANY", "RC")
check("one type", adjusted({one: 1000}, 65), {one: (65, 935)})
check("none waiting in the schedd", adjusted({one: 1000}, 0), {one: (0, 1000)})
check("more in the schedd than in the database", adjusted({one: 60}, 65), {one: (65, 0)})
check("a second type with none waiting", adjusted({one: 1000, rc: 0}, 65), {one: (65, 935), rc: (0, 0)})
check("two types waiting: unchanged", adjusted({one: 1000, other: 5}, 65), {one: (1000, 0), other: (5, 0)})
check("two types, none waiting: unchanged", adjusted({one: 0, other: 0}, 65), {one: (0, 0), other: (0, 0)})
check("option absent: unchanged", adjusted({one: 1000}, None), {one: (1000, 0)})
check("schedd not read: unchanged", adjusted({one: 1000}, RuntimeError("silent")), {one: (1000, 0)})

print("\nSubmission hosts")
good, bad = home / "good.json", home / "bad.json"
good.write_text(json.dumps({"s2": {"pool": "p2"}, "s3": {"pool": "p3"}}))
bad.write_text("{")
for host, n in {"LOCAL": 5, "s1,p1": 10, "s2,p2": 20, "s3,p3": 40}.items():
    schedd = schedds.setdefault(host, Schedd())
    schedd.answers = True
    ad = {"JobStatus": 1, "NumJobStarts": 0, "harvesterID": "check_v2", "EnteredCurrentStatus": int(time.time())}
    schedd.jobs = {i: dict(ad, ClusterId=i, ProcId=0, harvesterWorkerID=str(n)) for i in range(n)}
schedds["gone,p"] = Schedd()
schedds["gone,p"].answers = False


def count(constraint="NumJobStarts == 0", **config):
    try:
        return htcondor_monitor.HTCondorMonitor(waitingWorkersConstraint=constraint, **config).count_waiting_workers()
    except Exception:
        return "raised"


def updated(**config):
    return sorted({worker_id for worker_id, _ in htcondor_monitor.HTCondorMonitor(**config).report_updated_workers(300)})


check("option absent", count(constraint=None), None)
check("no host configured: the local schedd", count(), 5)
check("submissionHost_list", count(submissionHost_list=["s1,p1"]), 10)
check("condorHostConfig_list", count(condorHostConfig_list=[str(good)]), 60)
check("both, one host in each", count(submissionHost_list=["s1,p1", "s2,p2"], condorHostConfig_list=[str(good)]), 70)
check("unreadable host file", count(submissionHost_list=["s1,p1"], condorHostConfig_list=[str(bad)]), "raised")
check("one schedd silent", count(submissionHost_list=["s1,p1", "gone,p"]), "raised")
check("report_updated_workers, both lists", updated(submissionHost_list=["s1,p1"], condorHostConfig_list=[str(good)]), [10, 20, 40])
check("report_updated_workers, unreadable file skipped", updated(submissionHost_list=["s1,p1"], condorHostConfig_list=[str(bad), str(good)]), [10, 20, 40])

print(f"\n{failures} failed; work folder {home}")
sys.exit(1 if failures else 0)
