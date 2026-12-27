# Harvester version 2: trial on osgsub01

Status: proposed, 27 December 2026. Nothing is installed.

Harvester version 2 (HSF/harvester#326, `2.0.0-rc1`) is a rewrite of the
submission, monitoring and database code. It will replace the 0.7 series, on
which osgsub01 runs 0.7.5 with local patches. The trial runs a second
Harvester on osgsub01, serving only the idle test queue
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
| Code | branch `waiting-from-schedd-v2`, at a recorded commit, in its own Python environment under `/var/data/atlpan/harvester-v2` (391 GB free) |
| Identity | harvester ID `BNL_osg_harvester_v2_trial`; PanDA adds a new instance at its first heartbeat |
| Database | schema `HARVESTER_V2` in the MariaDB server on the host, with its own database user |
| Service | `panda_harvester-v2-trial`, with its own port, log folder and HTCondor configuration file |
| Queue | `BNL_OSG_PanDA_pilotest`, at most 10 pilots, 5 of them waiting |
| Pilots | a copy of the production pull template with the current production pilot, one core, one fixed image, and `EpicprodImageReady` true, since the image allocator does not serve this queue |
| Jobs | trial tasks of 20 events per job, sent to the queue |

The queue is defined in PanDA with eight cores and in push mode. The one-core
request and pull mode are set in the trial's own files; the definition in PanDA
stays as it is.

## Effect on production

- One setting of the production Harvester changes: its entry for
  `BNL_OSG_PanDA_pilotest` is set offline, so that the two do not both serve
  the queue. It is read without a restart.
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
| Pause | the instance's processes are stopped for 2 hours and continued | the waiting number is back at 5 within two submission cycles and every ended pilot is closed |
| Restart | the service is restarted during a submission | every pilot in HTCondor is in the database, once |
| Failed query | the instance's HTCondor configuration points for 15 minutes to an address that does not answer | no pilot changes state, no pilot is submitted above the limit, and submission resumes without a restart |
| Killed and held pilots | 3 waiting pilots removed with `condor_rm`, then 3 put on hold | replacements are submitted at the next cycle; the killed pilots are closed as cancelled |

The last test runs with and without `waitingWorkersConstraint`, to confirm the
table above on a real HTCondor.

The trial does not cover scale: production has 600 pilots waiting and 1,400
running, the trial 10.

## Removal

The service is stopped, the trial's pilots are removed by harvester ID, and
the production entry for the test queue is restored. The database schema and
the installation folder stay until their deletion is approved.
