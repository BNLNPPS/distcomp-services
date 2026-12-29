# Harvester version 2: trial on osgsub01

Status: approved by Torre Wenaus and installed on 27 December 2026 (dialog, "go
on the v2 trial."). The trial instance started at 13:37 ET. Results are recorded
under Tests, and what they mean for osgsub01 under Conclusion.

Harvester version 2 (HSF/harvester#326, `2.0.0-rc1`) is a rewrite of the
submission, monitoring and database code. It will replace the 0.7 series, on
which osgsub01 runs 0.7.5 with local patches. The trial runs a second
Harvester on osgsub01, serving only the test queue
`BNL_OSG_PanDA_pilotest`, and puts it through the faults that have stopped or
slowed OSG submission. The production Harvester keeps running as it is.

The result decides whether osgsub01 can move to version 2. The move itself is
a separate decision.

## What is known without a trial

[check_v2_branch.py](patches/waiting-from-schedd/check_v2_branch.py) runs
version 2's own database, monitor and submission decision on copies of a
queue's state, with HTCondor simulated (27 December 2026):

| State of the queue | Version 2 as it is | With HTCondor's count |
|---|---|---|
| 932 pilots ended while the host was paused (26 December) | submits again after its first round of checks, within seconds | submits at once |
| 535 of 600 waiting pilots gone from HTCondor | submits none until they are given up: after 1 hour, or 48 hours with `preserveUnknownWorkers` | submits at once |
| 535 of 600 waiting pilots held | submits none for 1 hour | submits at once |

HTCondor's count is the version 2 form of the
[waiting-from-schedd](CHANGES.md) change, on branch `waiting-from-schedd-v2` of
`wenaus/harvester`. The second state occurred on osgsub01: on 4 December 2026,
431 vanished pilots were counted as waiting.

Three things need a real HTCondor. Version 2 submits through HTCondor's Python
interface where 0.7 runs `condor_submit`, it renews its own connection to
HTCondor after an error, and its pilots have to be accepted by PanDA and run
jobs.

## Setup

| Part | Trial instance |
|---|---|
| Code | branch `waiting-from-schedd-v2` at commit `b7f647c2`, from 28 December 05:13 ET at `e53ed8db`, in its own Python 3.11 environment `/var/data/atlpan/harvester-v2/venv`, with HTCondor's Python library 25.0.17, the host's version |
| Identity | harvester ID `BNL_osg_harvester_v2_trial`; PanDA adds a new instance at its first heartbeat |
| Database | schema `HARVESTER_V2` in the MariaDB server on the host, with its own database user |
| Service | `panda_harvester-v2-trial`, port 3335, logs in `/var/data/atlpan/harvester-v2/log`, with its own HTCondor configuration file |
| Queue | `BNL_OSG_PanDA_pilotest`, at most 10 pilots, 5 of them waiting |
| Pilots | a copy of the production pull template with the current production pilot, one core, the 26.12.1 image, and `EpicprodImageReady` true, since the image allocator does not serve this queue; logs in `/var/data/atlpan/condor_logs/harvester-v2-trial` |
| Jobs | trial tasks of 20 events per job, sent to the queue |

The queue is defined in PanDA with eight cores and in push mode. The one-core
request and pull mode are set in the trial's own files; the definition in PanDA
stays as it is. The queue otherwise runs one canary job about every 7 hours
(site-canary); the trial's pilots serve those too, and their image has to stay
the canaries' image.

[v2-trial/configure.py](v2-trial/configure.py) writes the trial's files from the
production Harvester's, with each difference a named change, and stops if one no
longer matches. [v2-trial/root-setup.sh](v2-trial/root-setup.sh) creates the
schema, its user and the service unit. The pilot's runtime policy and queue data
are copies that name the test queue: the launcher otherwise gives a pilot of a
queue without a time limit in the policy the queue data of `BNL_OSG_PanDA_1`.

PCS sends a trial only to a queue whose pilots are reported to serve its image.
The Harvester host reporter (swf-monitor `scripts/harvester-reporter.py`,
version 1.10) reads the test queue from the trial's configuration while the
production entry is offline.

## Effect on production

- One setting of the production Harvester changes: its entry for
  `BNL_OSG_PanDA_pilotest` is set offline, so that the two do not both serve
  the queue. It is read without a restart
  ([v2-trial/live-test-queue.py](v2-trial/live-test-queue.py)).
- Each Harvester selects its pilots in HTCondor by harvester ID, so neither
  sees the other's.
- The trial adds at most 10 pilots to the 2,000 of production, under the same
  HTCondor user. The production instance uses 0.2 GB of memory; the host has
  10 GB available.

## Tests

One pilot runs one job to a registered output first. Each test then runs with
trial jobs queued.

| Test | How | Passes when |
|---|---|---|
| Ordinary work | 30 jobs | 5 pilots wait whenever jobs do, never more than 10 exist, every output is registered, and the pilots' HTCondor attributes match a production pilot's apart from the settings above |
| Pause | with at least 3 pilots running, the instance's processes are stopped for 2 hours and continued | the waiting number is back at 5 within two submission cycles and every ended pilot is closed |
| Restart | the service is restarted during a submission | every pilot in HTCondor is in the database, once |
| Failed query | the instance reaches HTCondor through a relay, which is frozen for 15 minutes: connections are accepted and not answered | no pilot changes state, no pilot is submitted above the limit, and submission resumes without a restart |
| Killed and held pilots | 3 waiting pilots removed with `condor_rm`, then 3 put on hold | replacements are submitted at the next cycle; the killed pilots are closed as cancelled |

The last test runs with and without `waitingWorkersConstraint`, to confirm the
table above on a real HTCondor.

[v2-trial/faults.sh](v2-trial/faults.sh) and, for the two that need root,
[v2-trial/faults-root.sh](v2-trial/faults-root.sh) hold the commands of the faults.
[v2-trial/schedd_relay.py](v2-trial/schedd_relay.py) is the relay; the instance
uses it when `configure.py --relay` has written its HTCondor configuration. A
change of that configuration alone would not interrupt a running instance, which
keeps the address of HTCondor in memory. Tried outside the service: a query
through the frozen relay raises `HTCondorException` after 20 seconds, and the
next one after the relay continues is answered. Submissions do not pass the
relay, because HTCondor's local authentication includes the server's address.

The trial does not cover scale: production has 600 pilots waiting and 1,400
running, the trial 10.

### Results

| Date (ET) | Observation |
|---|---|
| 12/27 13:47 | The service was restarted while it submitted its first pilot (to restore the production value of the service metrics setting). The interrupted submission reached neither HTCondor nor the database; 20 seconds later one pilot was submitted, present once in both. |
| 12/27 13:48 | Pilot `67262.0`, submitted through HTCondor's Python interface, has the attributes of production pilot `67129.5` apart from the settings above, the submission method and the library's version strings. |
| 12/27 15:13 | One pilot was submitted beyond the need. A pilot takes its job about 20 seconds after it starts; in that time HTCondor no longer counts the pilot as waiting, while PanDA still counts the job. This comes from `waitingWorkersConstraint`: the database's count changed 45 seconds after the start, when the job was already taken. The surplus is at most the pilots started in those seconds, and only when fewer jobs than the waiting limit are queued. |
| 12/27 15:23 | The first job (PanDA task 42973, job 7313418, 20 events) finished on pilot `67262.0`, which had waited 85 minutes for a slot. Its simulation and reconstruction files are at EIC-XRD and registered in JLab Rucio. |
| 12/27 15:25 | 30 jobs (PanDA task 42975) were submitted. The next cycle asked for 29 pilots and the limit lowered this to 4, for 5 waiting; the number stayed at 5. |
| 12/27 17:16 | Pilot `67262.0` ended after two hours and 13 jobs and was closed as finished. OSG gave the trial no further slot in the next hour; production's pilot starts fell in the same hours. |
| 12/27 18:38 | Killed pilots, with `waitingWorkersConstraint`: 3 waiting pilots were removed. 3 replacements were submitted 8 seconds later, and the removed ones were closed as cancelled within 12 seconds. |
| 12/27 18:39 | Held pilots, with `waitingWorkersConstraint`: 3 waiting pilots were put on hold. 3 replacements were submitted within 1 second. |
| 12/27 18:42 | Restart: not passed. The service was restarted within a second of a submission of 3 pilots. All 3 are in HTCondor, 2 in the database. Version 2 registers each pilot after HTCondor has accepted the batch, and the restart came between the second and the third. Pilot `67718.2` can run jobs and counts as waiting, but version 2 does not manage it. Version 0.7.5 has the same gap: it writes a record before the submission, without the HTCondor ID, and its monitor does not read that record. |
| 12/27 18:47 | After that restart no submission was decided for 5 minutes: the interrupted process had left the queue locked, for `queueLockInterval` (300 seconds, production's value). |
| 12/27 18:48 to 19:03 | Failed query: passed. The relay was frozen for 15 minutes. Every query failed after 20 seconds; no pilot changed state and none was submitted. The waiting number came from the database in that time (7, with 3 held pilots). 2 waiting pilots were removed during the freeze. At the first decision after it, less than a second after the relay continued, HTCondor's count was used again and the 2 removed pilots were closed. |
| 12/27 19:06 | Submission after a broken connection: passed. Submissions had failed at the relay's address since 19:03. The address files were replaced by the schedd's own; the next failure reopened the session with the new address and 2 pilots were submitted, 11 seconds after the change and without a restart. Queries recovered in the same way within 3 seconds when the relay was ended. |
| 12/27 19:09 to 19:40 | Held pilots, without `waitingWorkersConstraint`: 3 pilots were on hold since 18:39, and 2 waiting pilots were removed at 19:10. Version 2 counted 5 waiting pilots, the 3 held ones included, and submitted none until 19:40:28, one hour after the hold (`heldTimeout`), when it removed the held pilots and submitted 3. With the option the replacements had been submitted within 1 second. |
| 12/27 20:20 | A canary job of the test queue (job 7319939) finished on pilot `67718.2`, the one left out of the database. The pilot then ran 4 of the 30 jobs. PanDA and the pilot do not depend on version 2's record of it. |
| 12/27 20:24 to 20:27 | 5 waiting pilots started within 3 minutes. Each decision after a start submitted the replacements within 20 seconds, and 5 pilots waited again at 20:26:38. |
| 12/27 20:28 to 22:28 | Pause: passed, with the refill shown 5 minutes after the end. The processes were stopped for 2 hours with 6 pilots running and 5 waiting. In that time the 6 running pilots ended and the 5 waiting ones started. 4 seconds after the processes continued, version 2 counted no waiting pilot, as in HTCondor, and 3 seconds later the 5 ended pilots in its database were closed as finished. No job was queued any more, so no pilot was due until 300 further jobs arrived. The first decision after that, at 22:33:20, submitted 5 pilots, and 5 were waiting at the next one, 25 seconds later. The service was not restarted in between. |
| 12/27 20:47 | Ordinary work: passed. The 30 jobs of PanDA task 42975 finished at the first attempt with 20 events each, on 7 pilots. Their 60 files are registered in JLab Rucio, and the 30 reconstruction files were checked to be at EIC-XRD. Version 2 counted at most 10 pilots; HTCondor held 11 from 20:26, the pilot left out of the database at 18:42 included. |
| 12/27 22:31 | The 100 jobs of PanDA task 42977, queued for the pause, finished at the first attempt with 20 events each, on 11 pilots, most of them while version 2 was stopped. Their 200 files are registered in JLab Rucio. |
| 12/27 22:33 | 300 jobs (PanDA task 42978) were queued for a longer run without interruption. |
| 12/28 00:20 | No trial pilot ran for 4 minutes, with 239 jobs queued. 5 pilots had been waiting since 22:33; OSG started them at 00:24. Version 2 kept the waiting number at its limit throughout. |
| 12/28 01:56 | The limit of 10 pilots was exceeded: 14 existed, 10 of them running. This comes from `waitingWorkersConstraint` as first written. When 4 pilots started, HTCondor's waiting count fell at once, while the running count, taken from the database, rose only at the monitor's next check. The 4 pilots were in neither number, and 4 more were submitted. The excess is at most the number of pilots that started since that check. It happened again at 03:46 and 04:37. |
| 12/28 05:08 | Longer run: passed, apart from the limit above. The 300 jobs of PanDA task 42978 finished at the first attempt with 20 events each, on 25 pilots, in 6 h 35 min. Their 600 files are registered in JLab Rucio. Submission was decided 1,036 times, at most 37 seconds apart. Two broken connections to the PanDA server and one late set of job statistics passed without effect. The canary job 7336717 finished at 01:21. |
| 12/28 05:13 | The limit is corrected in commit `e53ed8db`: pilots that no longer wait in HTCondor count as running until the monitor has checked them. [check_v2_branch.py](patches/waiting-from-schedd/check_v2_branch.py) has the case; the previous commit fails it. The instance was restarted with the correction while no job was queued, and 300 further jobs were queued (PanDA task 42981). |
| 12/28 09:41 | Limit with the correction: passed. The 300 jobs of PanDA task 42981 finished at the first attempt with 20 events each, on 25 pilots, in 4 h 27 min. Their 600 files are registered in JLab Rucio. After the 14 earlier pilots had fallen to 10 at 05:52 ET, no submission decision counted more than 10 pilots and none existed beyond 10. At 18 decisions 1 to 3 pilots had just started and were counted as running. Submission was decided 690 times, at most 36 seconds apart. |

## Conclusion

Version 2 can do the work of osgsub01's Harvester. The 731 jobs of the five
trial tasks finished at the first attempt. Submission resumed without
a restart after a two-hour pause, after 15 minutes without an answer from
HTCondor and after a broken connection. The other local patches of 0.7.5 are
part of version 2.

Four points stand before a move:

- **The waiting count.** Version 2 needs `waitingWorkersConstraint`, proposed
  as HSF/harvester#329 on 29 December and not yet merged. Without it 3 held pilots stopped their replacements for an hour,
  and pilots that vanish from HTCondor would do so for up to 48 hours.
- **Scale.** The trial had at most 14 pilots. Production had 600 waiting and
  1,400 running on 28 December.
- **Release.** The trial ran a release candidate, `2.0.0-rc1`.
- **Restarts.** A restart during a submission can leave pilots outside the
  database, as with 0.7.5. They still run jobs. A planned restart belongs
  between two submissions.

The recommendation is to keep osgsub01 on 0.7.5, which meets its waiting limit,
until version 2 is released with the waiting count. The move would then begin
with a part of the pilots of `BNL_OSG_PanDA_1`, to test the scale.

## Removal

The service is stopped and disabled, the trial's pilots are removed by harvester
ID, and `v2-trial/live-test-queue.py online` restores the production entry for
the test queue; the host reporter then reads the queue from it again. The
database schema and the installation folder stay until their deletion is
approved.
