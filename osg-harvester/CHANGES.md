# osgsub01 changes

Newest first. Every change to Harvester's code goes upstream to HSF/harvester as a pull request (Torre Wenaus, 2026-10-29).

## 2026-12-28: trial instance of version 2, limit on the number of pilots corrected

- **By:** ePIC production operations (swf-1), within the trial approved by Torre Wenaus on 2026-12-27.
- **Why:** with the waiting pilots counted in HTCondor and the running ones in the database, a pilot that had just started was in neither number. The trial had 14 pilots with `maxWorkers` 10 at 01:56 ET ([V2_TRIAL.md](V2_TRIAL.md)).
- **What:** 05:13 ET: `worker_adjuster.py` of the trial's environment was replaced by the file of `waiting-from-schedd-v2` at `e53ed8db` (SHA-256 `96ffc295…` before, `e4735744…` after), and `panda_harvester-v2-trial` was restarted at 05:13:52 ET.
- **Production:** not changed. The patch installed in 0.7.5 on 2026-12-26 adds the two numbers in the same way. `BNL_OSG_PanDA_1` has `maxWorkers` 10000 and had 2,000 pilots at 05:14 ET, so the limit has no effect there.
- **Verified:** [patches/waiting-from-schedd/check_v2_branch.py](patches/waiting-from-schedd/check_v2_branch.py) with pilots started since the last check: at the limit none is submitted, 50 below it 50 are; `b7f647c2` submits 80 in both cases. The service submitted none with 4 waiting and 10 running after the restart. In the following 300 jobs, to 09:41 ET, the trial kept to 10 pilots, with pilots just started at 18 of its submission decisions.
- **Rollback:** copy `/var/data/atlpan/harvester-v2/worker_adjuster.py.b7f647c2` back and restart the service.

## 2026-12-27: a trial of Harvester version 2 on the test queue

- **By:** ePIC production operations (swf-1), on Torre Wenaus's word (dialog, 2026-12-27, "go on the v2 trial.").
- **Why:** version 2 (HSF/harvester#326) will replace the 0.7 series. The trial decides whether osgsub01 can move to it ([V2_TRIAL.md](V2_TRIAL.md)).
- **What:**
  - 13:33 to 13:35 ET: a second Harvester in `/var/data/atlpan/harvester-v2`, branch `waiting-from-schedd-v2` of `wenaus/harvester` at `b7f647c2`, configured by [v2-trial/configure.py](v2-trial/configure.py).
  - 13:37 ET: [v2-trial/root-setup.sh](v2-trial/root-setup.sh) created the schema `HARVESTER_V2`, the database user `harvester_v2` with rights on that schema only, and `/etc/systemd/system/panda_harvester-v2-trial.service`. The service was started and enabled at 13:37:57 ET, and restarted at 13:47 ET with the production value of `[service_monitor]` `active`.
  - 13:37:40 ET: [v2-trial/live-test-queue.py](v2-trial/live-test-queue.py) `offline` changed one value in the production Harvester's `panda_queueconfig.json`, `BNL_OSG_PanDA_pilotest` `queueStatus` from `online` to `offline`. No restart: Harvester rereads the file every 10 minutes.
- **Verified:** the instance created its 15 tables, reached the PanDA server at its first cycle and submitted no pilot while the queue had no jobs. Its HTCondor library and `condor_q` both count 599 waiting production pilots. The production service was not restarted and kept 600 waiting.
- **Rollback:** V2_TRIAL.md, Removal. The previous queue configuration is `panda_queueconfig.json.before-v2-trial-20261227T183740Z`.

## 2026-12-26: waiting pilots counted in HTCondor, and every pilot checked from one list

- **By:** ePIC production operations (swf-1), on Torre Wenaus's word (dialog, 2026-12-26, "harvester has to be fixed, has to be robust, across the full pilot inventory, to sustain the 600 waiting, 600 live healthy waiting. the ball should always be in the OSG court for acquiring the next pilot slot").
- **Why:** osgsub01's virtual machine was paused from 03:47 to 12:33 ET (its uptime is 8 h 47 min short of the time since its recorded boot). When it resumed, every pilot was overdue for a check, and the monitor's hourly database pass and its 30-second FIFO pass ran together. The FIFO pass drops a worker that the database pass has locked (`monitor.py`, "skip if not locked"): 1,058 of the 1,622 active workers it checked between 12:33 and 12:38 ET left the FIFO, all of them in the overlapping database pass. The database pass returns a worker to the FIFO only when its last check is between 3 and 6 hours old, so none returned. They were then checked once an hour, and an ended worker needs two checks to be closed, because `trigger_next_lookup` is skipped while the FIFO is enabled. From 13:35 ET 932 ended workers were known as ended and still counted as waiting: Harvester submitted one pilot between 12:30 and 14:21 ET, with 65 to 78 pilots waiting at 14:14 to 14:20 ET against the limit of 600. The FIFO is also kept in `/dev/shm` and is not rebuilt at a start, so a reboot loses all of it. HSF/harvester 0.7.6 and master carry the same code; its unreleased version 2 has no FIFO.
- **What:**
  - 14:21 ET: [recheck-lost-workers.py](recheck-lost-workers.py) `--minutes 20`, run as `atlpan`, returned the 1,054 workers outside the FIFO to it. Harvester submitted 190 pilots at 14:22 ET and had 600 waiting at 14:25 ET.
  - 14:27 ET: [patches/waiting-from-schedd/edits.json](patches/waiting-from-schedd/edits.json), built with `prepare.py` and installed with `host-install.py --prefix /opt/harvester`. Before each submission the adjuster takes the number of waiting pilots from the schedd, by a query made at that moment, where the queue's monitor configuration gives `waitingWorkersConstraint`. The database's number is used when the option is absent, when the queue has more than one resource type or when the schedd does not answer.
  - 14:27 ET: [configure-worker-checks.py](configure-worker-checks.py). `[monitor]` `fifoEnable` False, `checkInterval` 60 (was 3600) and `sleepTime` 10 (was 600): every active worker is checked from the database once a minute, and an ended worker is closed at the next pass. `[submitter]` `queueLockInterval` 300 (was 900, from `lockInterval`): the time after which a queue locked by an interrupted submission cycle is taken up. `BNL_OSG_PanDA_1` `monitor.waitingWorkersConstraint`: the queue's pilots with `NumJobStarts == 0`, since the submit template lets a pilot start once.
- **Installed:** stamp `20261226T1930Z`, `panda_harvester-uwsgi` restarted at 14:27:33 ET; record `/opt/harvester/waiting-from-schedd-20261226T1930Z/install.json`. SHA-256 before and after: `worker_adjuster.py` `e5012fed…`, `7a97e6ee…`; `htcondor_monitor.py` `02b87dfa…`, `4eaf4dcd…`; `htcondor_utils.py` `741a7b15…`, `76414b2e…`.
- **Verified:** before installation, [patches/waiting-from-schedd/check_on_host.py](patches/waiting-from-schedd/check_on_host.py) ran the patched adjuster on the host against the live schedd. With 1,043 waiting in the database and none in the schedd it submits 300, the most in one cycle, where the installed code submits none; with 600 in the schedd it submits none, whatever the database holds; with an unreadable constraint or a schedd that does not answer it uses the database's number. After the restart: 600 waiting in the schedd and in the database, all 600 with `EpicprodImageReady` true, 321 running, and database passes of 129, 314 and 331 workers in 0.6, 3.9 and 1.3 seconds. From 14:31 to 15:51 ET 151 pilots started and Harvester submitted 151; the waiting count at its 210 submission decisions was 593 to 600, with no error in the monitor's log.
- **Rollback:** `host-install.py --bundle bundle --stamp 20261226T1930Z --prefix /opt/harvester --rollback` in `/tmp/upgrade-20261226-waiting/`; restore `panda_harvester.cfg` and `panda_queueconfig.json` from their copies `.before-worker-checks-20261226T192732Z`; restart `panda_harvester-uwsgi`. With `fifoEnable` True again, run `recheck-lost-workers.py` after the restart, since the FIFO's content dates from 14:27 ET.
- **Upstream:** branch `waiting-from-schedd` of `wenaus/harvester`, from HSF/harvester master (0.7.6), kept without a pull request. The branch differs from the installed patch in one respect: the count covers the hosts of `condorHostConfig_list` as well as `submissionHost_list`, and falls back to the database when any of them cannot be read. The installed patch reads `submissionHost_list` or the local schedd, which is correct for osgsub01, where the queue uses the local schedd. [patches/waiting-from-schedd/check_branch.py](patches/waiting-from-schedd/check_branch.py) checks the branch without a Harvester host: 16 checks passed on 2026-12-26. Version 2 (HSF/harvester#326) takes the number from the database too. Its form of the change is branch `waiting-from-schedd-v2` of `wenaus/harvester`, from HSF/harvester `v2`, written on 2026-12-27 and checked by [patches/waiting-from-schedd/check_v2_branch.py](patches/waiting-from-schedd/check_v2_branch.py); pull request HSF/harvester#329, opened 2026-12-29 on Torre's word. The master-based branch is not used. Version 2 has no FIFO and recovers from a pause by its own checks; the change concerns pilots that vanished from HTCondor or are held ([V2_TRIAL.md](V2_TRIAL.md)).

## 2026-12-25: BNL_OSG_PanDA_1 pilots can also run Event Service

- **By:** ePIC production operations (swf-1), on Torre Wenaus's word (dialog, 2026-12-24, "we should validate this pilot fully if you haven't done so already, and deploy. so we are ready if/when we want OSG ES.").
- **Why:** Event Service jobs at OSG needed test pilots of their own; with this build the production pilots can take them when Event Service is turned on. It is off at OSG, and ordinary jobs run as before.
- **What:** at 00:37:04 ET swf-epicprod `scripts/retarget-native-grex.py --site osg --es` pointed `submit_pilot2_pull_bnl_osg.sdf` at `/var/data/atlpan/harvester_common/native-osg-epic5-es-a478c31`, tag `osg-epic5-es-a478c31`. Its archive (SHA-256 `afef53c4…`) is the previous production archive (`5f5eb1d6…`) with the Event Service patches of swf-epicprod `scripts/build-native-es-batch.py` (commit `a478c31`; [../pilot/CHANGES.md](../pilot/CHANGES.md)). The template also transfers `es-channel.tar.gz` and sets six environment variables that only Event Service jobs read. Template SHA-256 before `a39e53d4…`, after `b355668b…`. No restart: Harvester reads the template at each submission.
- **Verified:** six trials (tasks 42922 to 42927) and 20 pilots on production jobs, 23:04 to 00:36 ET: 66 jobs finished, none failed, all outputs registered and logs stored. Record: swf-epicprod `docs/OSG_SUBMISSION.md` (25 December 2026).
- **Rollback:** restore `submit_pilot2_pull_bnl_osg.sdf.before-epic5-es-a478c31-20261225T053704Z`, or retarget to `native-osg-epic5-5524b19`, which stays in place; either changes future submissions only.

## 2026-12-21: BNL_OSG_PanDA_1 pilots serve 26.12.1

- **By:** ePIC production operations (swf-1), on Sakib Rahman's request (epic-prod-ops, 2026-12-21 09:37 ET, in the thread "Request: Add 26.12.0 to list of images that pilots serve").
- **Why:** the front places a task on OSG only when the queue's pilots report serving its image; tasks of 26.12.1 need `/cvmfs/singularity.opensciencegrid.org/eicweb/eic_xl:26.12.1-stable`, which is published there.
- **What:** at 09:48:03 ET the allocator's policy `/var/data/atlpan/harvester_common/image-allocation-20261024/image-policy.json` was replaced by swf-epicprod `pilot/native/image-policy.json` with the image added (SHA-256 `67f75d68…`). Nothing else changed: the allocator, template, cron and workers are as before. Procedure: swf-epicprod `docs/OSG_SUBMISSION.md` (Image allocation within the shared waiting budget).
- **Verified:** the allocator's 09:56 ET cycle lists the four images, and osgsub01's 09:56 ET report gives BNL_OSG_PanDA_1 mode `bound` with the four images. No 26.12.1 job has run on the queue yet.
- **Rollback:** restore `image-policy.json.before-26.12.1-20261221T144803Z` beside it; the next two-minute cycle reads it.

## 2026-12-17: BNL_OSG_PanDA_1 pilots serve 26.12.0

- **By:** ePIC production operations (swf-1), on Sakib Rahman's request (epic-prod-ops, 2026-12-17 12:47 ET, "Request: Add 26.12.0 to list of images that pilots serve").
- **Why:** the first 26.12.0 tasks need the image `/cvmfs/singularity.opensciencegrid.org/eicweb/eic_xl:26.12.0-stable` (configuration "26.12.0 Standard Production"); the front places a task on OSG only when the queue's pilots report serving its image.
- **What:** at 13:03:58 ET the allocator's policy `/var/data/atlpan/harvester_common/image-allocation-20261024/image-policy.json` was replaced by swf-epicprod `pilot/native/image-policy.json` with the image added (SHA-256 `45c779ca…`). Nothing else changed: the allocator, template, cron and workers are as before. Procedure: swf-epicprod `docs/OSG_SUBMISSION.md` (Image allocation within the shared waiting budget).
- **Verified:** the allocator's 13:04 ET cycle lists the three images, and osgsub01's 13:05 ET report gives BNL_OSG_PanDA_1 mode `bound` with the three images; the 13:04 ET report, made during the allocator's cycle, read `unknown` for that one minute.
- **Rollback:** restore `image-policy.json.before-26.12.0-20261217T180358Z` beside it; the next two-minute cycle reads it.

## 2026-12-09

- upgrade of condor to an emergency security release (25.0.17), requested by OSG (otherwise access to OSG pool from this AP will be blocked). 

## 2026-12-08: BNL_OSG_PanDA_1 pilots from the epic5 build

- **By:** ePIC production operations (swf-1), on Torre Wenaus's word (dialog, 2026-12-08, "make sure osg prod pilot is up to date").
- **Why:** the OSG template still named `native-local-schedconfig-20261025T151524Z`, built from upstream 3.14.3.3, while GREX and JLab run the epic5 build and its fixes ([../pilot/CHANGES.md](../pilot/CHANGES.md)).
- **What:** at 08:23:45 ET swf-epicprod `scripts/retarget-native-grex.py --site osg` pointed `submit_pilot2_pull_bnl_osg.sdf` at `/var/data/atlpan/harvester_common/native-osg-epic5-5524b19`, tag `osg-epic5-5524b19`. Its archive (SHA-256 `5f5eb1d6…`) is built by swf-epicprod `pilot/native-canary/build.py --production` from `pilot3-3.14.3.3-epic5.tar.gz` with the build patches of swf-epicprod `5524b19`. The heartbeat stays at 1,800 s; the launcher's changes act only under options the template does not set; the other runtime files are byte-identical to the previous runtime's. No restart: Harvester reads the template at each submission.
- **Verified:** trial task 42412, job 7024159, on pilot `56546.0` (the new tag) at UConn, 08:31 to 08:49 ET: 20 events simulated and reconstructed, both outputs registered, the log uploaded to `EIC-XRD-LOG`, every error code zero.
- **Rollback:** retarget to `native-local-schedconfig-20261025T151524Z`, which stays in place, or restore `submit_pilot2_pull_bnl_osg.sdf.before-epic5-5524b19-20261208T132345Z`; either changes future submissions only. Record: swf-epicprod `docs/OSG_SUBMISSION.md` (8 December 2026).

## 2026-12-04: the monitor reads a killed worker's kill order from the database

- **By:** ePIC production operations (swf-1), on Torre Wenaus's word (dialog, 2026-12-04, "make the fix").
- **Why:** the 2026-11-04 change never acted. It ends a worker of unknown state past `checkTimeout` when its kill is due, but read the kill order from the worker object the monitor checks; with the FIFO enabled that object is the stored copy enqueued before the kill was ordered, and the kill order is written to the database only, so the copy's `killTime` stayed `None`. Worker 2638234, killed for queuing longer than 172800 s at 08:11 UTC on 2026-12-03, was retained at all 397 checks of 2026-12-04 while the sweeper repeated its kill every three minutes; no retained monitor log (from 2026-11-25) records the branch acting. Its 2026-11-04 tests built the worker with the kill order set, which the FIFO path never does. The 431 workers of the entry below were its result.
- **What:** [patches/kill-order-from-database/edits.json](patches/kill-order-from-database/edits.json), built from the installed `harvesterbody/monitor.py` with [../panda-server/patches/prepare.py](../panda-server/patches/prepare.py) and installed with [../panda-server/patches/host-install.py](../panda-server/patches/host-install.py) `--prefix /opt/harvester`: in that branch the kill order is read with `get_worker_with_id`, falling back to the object's when the read fails. A worker without a kill order, or with a delayed kill not yet due, is kept as before.
- **Installed:** 12:31 UTC (stamp `20261204T1231Z`), `panda_harvester-uwsgi` restarted; record `/opt/harvester/kill-order-from-database-20261204T1231Z/install.json`. Before: SHA-256 `606f020c…`, the 2026-11-04 `after` value; after: `be6f7c5e…`.
- **Verified:** before installation, the timeout branch extracted from the installed file and from the patched one was run with a stored copy lacking the kill order and a database holding it: the installed file retained the worker without reading the database (the field fault), the patched one ended it; the patched file kept a worker with no kill order, with a delayed kill not yet due, or whose database read failed, ended one whose own copy held a due order when the read failed, and left other monitors' timeout kill and the within-timeout path unchanged. The installer's dry run, then the after-checksum read back; the monitor and submitter cycling with no error after the restart. In the field it acts on the next worker killed for queuing too long: the 122 workers waiting at installation were submitted at 04:15 UTC on 2026-12-04 and reach the limit at 04:15 UTC on 2026-12-06.
- **Rollback:** `host-install.py --bundle <bundle> --stamp 20261204T1231Z --prefix /opt/harvester --rollback` with the bundle in `/tmp/upgrade-20261204-killorder/bundle/` (or restore `monitor.py.before-kill-order-from-database-20261204T1231Z` beside the file, keeping owner and mode), then restart `panda_harvester-uwsgi`.
- **Upstream:** branch `kill-order-from-database` of `wenaus/harvester`, from HSF/harvester master, which carries the defect since #321 merged; pull request HSF/harvester#327, opened 2026-12-04 on Torre's word, merged the same day (merge commit `5716c804`). The local patch stays until an upgrade to a release that carries it. The pull request also added a compiled file, `pandaharvester/harvesterbody/__pycache__/monitor.cpython-311.pyc`, in error; it is on HSF/harvester master, and its removal is outstanding.

## 2026-12-04: 431 vanished BNL_OSG_PanDA_1 workers ended as cancelled

- **By:** ePIC production operations (swf-1), on Torre Wenaus's word (dialog, 2026-12-04 07:20 ET, "1 ok").
- **Why:** Harvester counted 553 `BNL_OSG_PanDA_1` workers as `submitted` against the queue's waiting limit of 600, while the schedd held 122, so it would add only 47 pilots when OSG work resumed. The other 431, submitted from 2026-11-20, were absent from the schedd queue; its history recorded 429 as removed and held no record of 2. The 2026-11-04 change ends only a worker whose kill Harvester ordered, so these were kept. First raised by the watcher on 2026-12-03.
- **What:** [reconcile-vanished-workers.py](reconcile-vanished-workers.py), run as `atlpan` with `--site BNL_OSG_PanDA_1 --before 2026-12-04T06:00` at 12:21 UTC.
- **Verified:** the dry run, repeated just before the change, listed exactly the 431 and kept the 122 in the schedd queue; the run reported 431 ended, none failed. PanDA's `harvester_workers` received the cancellations through the propagator.
- **Rollback:** none applicable; the batch jobs no longer exist.

## 2026-11-17: BNL_OSG_PanDA_1's executableFile names the direct-pilot launcher

- **By:** Claude swf-9, for Torre Wenaus (2026-11-17, "change them").
- **What:** at 22:38 ET `BNL_OSG_PanDA_1` names its template's launcher, `native-local-schedconfig-20261025T151524Z/epic-native-pilot.sh`, as `executableFile` in place of `bnlpanda.runpilot2-wrapper.sh`. The template's `executable` already overrode it; submission is unchanged.
- **Rollback:** `panda_queueconfig.json.before-exe-direct-20261118T033842Z`.

## 2026-11-17: BNL_OSG_EPIC_PROD_1 off the obsolete retired pilot

- **By:** Claude swf-9, for Torre Wenaus (his word of 2026-11-17: "GET OBS PILOT REFS OUT OF BNL_OSG_EPIC_PROD_1 IN CASE WE EVER USE IT, AND SO AS NOT TO CONFUSE").
- **What:** at 22:36 ET the retired queue's entry in `/opt/harvester/etc/panda/panda_queueconfig.json` names the direct-pilot template `BNL_OSG_PanDA_1` uses, `submit_pilot2_pull_bnl_osg.sdf`, and that template's launcher as `executableFile`, in place of its own template (the retired pilot by canary `--piloturl`) and `bnlpanda.runpilot2-wrapper.sh`. `/etc/cron.d/osg-node-guard-clause` now rewrites the one template. The old template is renamed `submit_pilot2_pull_bnl_osg_epicprod.sdf.retired-pilot-20261118T033604Z`. The queue stays `offline`.
- **Rollback:** `panda_queueconfig.json.before-prod1-direct-20261118T033604Z` beside the configuration; the cron file's copy is `harvester_common/node-guard/osg-node-guard-clause.cron.before-prod1-direct-20261118T033604Z`; rename the template back.

## Local changes on the host

Installed Harvester 0.7.5 from HSF/harvester commit `f44053ba`, under `/opt/harvester/lib/python3.11/site-packages/pandaharvester/`. The comparison of the installed package with that commit ([audit/installed_blobs.py](audit/installed_blobs.py) with [../panda-server/audit/compare.py](../panda-server/audit/compare.py)) must name exactly the files of this table; other differing files are dated backups and an editor copy.

```
(echo "/opt/harvester/bin/python -I - <<'PY'"; cat audit/installed_blobs.py; echo PY) | ../bin/on_harvester.py osgsub01 > /tmp/installed.json
python3 ../panda-server/audit/compare.py /tmp/installed.json <harvester checkout>
```

| File | Change | Since | Upstream |
|---|---|---|---|
| `harvestermonitor/htcondor_monitor.py` | worker safety: a failed schedd query leaves the batch's worker states unchanged and reports the failure, instead of an empty answer that reads every worker as missing; HTCondor workers of unknown state are kept past `checkTimeout`. Regulation: the condor-history age limit has a floor, `monitor.historyMaxAgeFloor`. Waiting count: `count_waiting_workers` with the option `waitingWorkersConstraint` | 2026-10-25; 2026-10-22; 2026-12-26 | worker safety: merged 2026-11-06, HSF/harvester#321. Regulation: merged 2026-11-09, HSF/harvester#322. Waiting count: version 2 form opened 2026-12-29, HSF/harvester#329. The local patches stay until an upgrade to a release that carries them |
| `harvesterbody/monitor.py` | worker safety: workers of a failed query keep their status, unchecked, with a `WORKER_STATE_UNVERIFIED` message; a worker of unknown state past `checkTimeout` is kept when the plugin sets `preserveUnknownWorkers`, unless its kill is due, when it is ended as cancelled; the kill order is read from the database, since the FIFO's stored copy of the worker never receives it. Regulation: the FIFO check interval has a ceiling, `monitor.fifoMaxCheckInterval` | 2026-10-25, 2026-11-04, 2026-12-04; 2026-10-22 | worker safety: merged 2026-11-06, HSF/harvester#321, with the kill order read from the object; the database read merged 2026-12-04, HSF/harvester#327. Regulation: merged 2026-11-09, HSF/harvester#322 |
| `harvestermisc/htcondor_utils.py` | worker safety: a failed command-line query raises. Waiting count: `count_waiting_jobs` | 2026-10-25; 2026-12-26 | worker safety: merged 2026-11-06, HSF/harvester#321. Waiting count: version 2 form opened 2026-12-29, HSF/harvester#329 |
| `harvesterbody/cacher.py` | regulation: a per-key refresh interval, `cacher.refreshSecondsByKey` (job statistics refreshed faster than the rest) | 2026-10-22 | merged 2026-11-09, HSF/harvester#322 |
| `harvesterbody/worker_adjuster.py` | regulation: missing or stale job demand, older than `submitter.jobStatsMaxAge`, holds new pilot submissions (`REGULATION_HOLD`). Waiting count: the number of waiting workers comes from the monitor plugin where it counts them in the batch system | 2026-10-22; 2026-12-26 | regulation: merged 2026-11-09, HSF/harvester#322. Waiting count: version 2 form opened 2026-12-29, HSF/harvester#329 |
| `harvesterbody/propagator.py` | a PanDA kill command marks the job's workers to be killed after 600 seconds, so that HTCondor returns the pilot's stdout first; by PanDA operations at BNL, not recorded beyond the comment in the file | 2026-07-09 | not proposed; uses the existing `delay_seconds` of `mark_workers_to_kill_by_pandaid` |

The worker-safety change is on branch `htcondor-query-failure-keeps-workers` of `wenaus/harvester`, off HSF/harvester master, tested 2026-10-30 (the 13 regression checks of swf-epicprod `tests/test_worker_monitor_safety.py` against master's sources; black, isort and flynt; the repository's compile check); pull request HSF/harvester#321, opened 2026-10-30; the ending of a killed worker was added to it on 2026-11-04; merged 2026-11-06. In that form, keeping workers of unknown state past `checkTimeout` is the HTCondor monitor option `preserveUnknownWorkers`, off by default, where the installed patch has it always on: a Harvester upgrade that carries the change needs the option set in the monitor section of the `BNL_OSG_PanDA_1` queue configuration.

The regulation changes of 2026-10-22 are installed by swf-epicprod `scripts/configure-osg-regulation.py` and described in swf-epicprod `docs/REGULATION_AUDIT_2026-10-22.md`; each reads a configuration value and does nothing when it is absent. They are on branch `regulation-options` of `wenaus/harvester`, off HSF/harvester master, tested 2026-10-30 (black, isort and flynt; the repository's compile check; each option's own statements run with stubbed boundaries, on the branch and on the four files installed here, with the same results); pull request HSF/harvester#322, opened 2026-10-30, merged 2026-11-09. In that form a held submission logs `job statistics missing or older than jobStatsMaxAge=...` instead of `REGULATION_HOLD`, which nothing reads.

## 2026-11-04: the monitor ends a killed worker the schedd no longer holds

- **By:** ePIC production operations (swf-1), on Torre Wenaus's word (dialog, 2026-11-04, "do 2").
- **Why:** the 421 workers ended by hand on 2026-11-03 were killed by Harvester itself: worker 2570166, submitted 2026-10-31 17:23:39 UTC, was marked to kill at 2026-11-02 17:23:54 for queuing longer than `workerQueueTimeLimit` (172800 s), and the sweeper removed its batch job at 17:24:12. From the next check the job was in neither `condor_q` nor the history query, which skips a worker submitted longer ago than the history age limit, so its state was unknown, and the worker-safety change kept it past `checkTimeout` while the sweeper repeated the kill every three minutes (`panda-monitor.log-20261103.gz`, `panda-sweeper.log-20261103.gz`).
- **What:** [patches/killed-unknown-workers/edits.json](patches/killed-unknown-workers/edits.json), built from the installed `harvesterbody/monitor.py` with [../panda-server/patches/prepare.py](../panda-server/patches/prepare.py) and installed with [../panda-server/patches/host-install.py](../panda-server/patches/host-install.py) `--prefix /opt/harvester`: a worker of unknown state past `checkTimeout` whose kill is due (`killTime` set and not in the future) is ended as cancelled, keeping a pilot error already recorded; any other worker of unknown state is kept as before. The same change is on HSF/harvester#321.
- **Installed:** 21:53 UTC (stamp `20261104T2215Z`), `panda_harvester-uwsgi` restarted; record `/opt/harvester/killed-unknown-workers-20261104T2215Z/install.json`. Before: SHA-256 `c257fcea…`, the 2026-10-25 `after` value; after: `606f020c…`.
- **Verified:** the installer's dry run, then the after-checksum read back; the monitor, submitter and sweeper cycling with no error after the restart. Before installation, the branch was run with mocked boundaries: a worker without a kill order, or with a delayed kill not yet due, is kept; a worker whose kill is due is cancelled; without `preserveUnknownWorkers` the timeout kill is unchanged. In the field it acts on the next worker Harvester kills after its batch job has left the history window.
- **Rollback:** `host-install.py --bundle <bundle> --stamp 20261104T2215Z --prefix /opt/harvester --rollback` with the bundle in `/tmp/upgrade-20261104-killed/` (or restore `monitor.py.before-killed-unknown-workers-20261104T2215Z` beside the file, keeping owner and mode), then restart `panda_harvester-uwsgi`.

## 2026-11-03: 421 vanished BNL_OSG_PanDA_1 workers ended as cancelled

- **By:** ePIC production operations (swf-1), on Torre Wenaus's word (dialog, 2026-11-03 10:12 ET).
- **Why:** Harvester held 421 `BNL_OSG_PanDA_1` workers as `submitted`, submitted 2026-10-31 17:23-17:56 UTC. The schedd held none of them and its history recorded all 421 as removed. The worker-safety change keeps an HTCondor worker of unknown state past `checkTimeout`, and the sweeper's kill, repeated every cycle since, found nothing to remove and changed nothing, so the 421 counted against the queue's waiting limit of 600: Harvester submitted no pilot for activated jobs (four canary jobs waited from 2026-11-03 03:07 ET) and could have added at most 179.
- **What:** [reconcile-vanished-workers.py](reconcile-vanished-workers.py), installed in `/var/data/atlpan/harvester_common/worker-reconcile/`, run as `atlpan` with `--site BNL_OSG_PanDA_1 --before 2026-11-01T00:00` at 15:16 UTC: 421 candidates, schedd queue empty, none carrying a PanDA job, history `removed` for all 421; 421 set to `cancelled` with Harvester's `WorkSpec.set_status` and `DBProxy.update_worker` (condition: status still `submitted`), diagnostic "batch job removed (condor history) and absent from the schedd". Record line in `reconcile.log` there.
- **Verified:** the dry run listed exactly the 421 before the change; the run reported 421 ended, none failed. By 15:20 UTC PanDA's `harvester_workers` held the 421 as cancelled, Harvester had submitted 8 new pilots for the queue and 4 were running.
- **Rollback:** none applicable; the batch jobs no longer exist.
- **Open:** closed 2026-11-04: the monitor now ends a killed worker the schedd no longer holds (above).

## 2026-10-25: a failed schedd query no longer cancels workers (recorded 2026-10-30)

- **By:** ePIC production operations (swf-2), on Torre Wenaus's word ("INSTALL IT"), after an independent review (swf-3). Recorded here on 2026-10-30 by swf-1: the installation was recorded only in swf-epicprod `docs/HARVESTER_WORKER_STATE.md`.
- **Why:** after an HTCondor schedd outage on 2026-10-25, 348 active PanDA jobs were attached to workers recorded as cancelled. The HTCondor monitor turned a failed query into an empty result, and the monitor body turned repeated unknown results into cancellation.
- **What:** the three files above, from swf-epicprod commit e7d5eb9 (`scripts/prepare-harvester-monitor-safety.py`). The matching PanDA server change, refusing new dispatch to an ended worker, is in [panda-server/UPGRADE.md](../panda-server/UPGRADE.md) (Local changes on the host).
- **Installed:** 17:20:38 UTC, `panda_harvester-uwsgi` restarted; manifest `/opt/harvester/worker-safety-20261025T172038Z/installation.json` with each file's SHA-256 before and after. On 2026-10-30 all three files still match the manifest's `after` values.
- **Rollback:** restore the copies beside each file, suffix `.before-worker-safety-20261025T172038Z`, keeping owner and mode, then restart `panda_harvester-uwsgi`.

## 2026-10-28: pilot-log retention

- **By:** ePIC production operations (swf-1), on Torre Wenaus's word.
- **What:** at 00:46 ET a one-off pass gzipped the pilot logs idle 6 hours and
  not named by a queued job: 394,824 files, 447 GB before compression (list
  and log in `/var/log/epicprod-pilot-log-gzip/20261028T044649Z.*`). Then
  `pilot-log-retention.py` was installed with an hourly cron entry as
  `atlpan`: compress after 6 hours, remove hour directories after 6 days
  ([README.md](README.md#pilot-log-retention)).
- **Why:** `/var` was at 92%, 42 GB free of 520 GB; 437 GB of it was pilot
  logs back to 21 October, rotated by nothing.
- **Verified:** the installer's `--dry-run` as `atlpan`, then the first
  hourly run's line in `retention.log`.
- **Rollback:** `./install-pilot-log-retention.sh --remove` stops it;
  `gunzip` restores a compressed log. Removed logs are not recoverable.
