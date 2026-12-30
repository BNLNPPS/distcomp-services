# Perlmutter harvester: change log

Every change to the harvester `Perlmutter_test_1` and its configuration,
newest first: the date, the role that made the change, what changed with its
motivation, how it was verified, and the rollback copy.

## 2026-12-30 11:47 ET: NERSC_Perlmutter_epic_es to eleven workers, for a target of ten nodes

- By: Claude swf-1, on Torre's order (2026-12-30, swf-1 dialog: "go to 10 now
  at perl", "set it up to accept up to 10", "do the same 5/6 trick we did at 5
  10/11").
- Changed in `panda_queueconfig.json`, queue `NERSC_Perlmutter_epic_es` only:
  `maxWorkers` 6 to 11, `nQueueLimitWorker` 6 to 11. In SysConfig with it:
  `front.queue.NERSC_Perlmutter_epic_es.nodes` and `comp.node_ceilings`, 6 to
  11. The values stood at 12 from 11:41 ET and at 10 from 11:45 ET.
- Why: a target of ten nodes, with one more request in line as at five and six.
- Verified: read back as 11 and 11 at 11:47 ET; owner and mode unchanged. The
  queue had five activated jobs, so no further worker was submitted. Ten nodes
  at once have not been run.
- Backups: `panda_queueconfig.json-backup-20261230T164114Z` (at 6),
  `-20261230T164523Z` (at 12), `-20261230T164638Z` (at 10). Rollback:
  `queueconfig.py set NERSC_Perlmutter_epic_es maxWorkers=6 nQueueLimitWorker=6
  --apply`, and the two SysConfig keys back to 6.

## 2026-12-29 16:49 ET: NERSC_Perlmutter_epic_es to six workers, for a target of five nodes

- By: Claude swf-1, on Torre's order (2026-12-29, swf-1 dialog: "yes, raise
  it. but where we mention our target number, it is still 5, we use a strategy
  to keep actual delivered throughput close to our target").
- Changed in `panda_queueconfig.json`, queue `NERSC_Perlmutter_epic_es` only:
  `maxWorkers` 5 to 6, `nQueueLimitWorker` 5 to 6. In SysConfig with it:
  `front.queue.NERSC_Perlmutter_epic_es.nodes` and `comp.node_ceilings`, 5 to 6.
- Why: a node waits about an hour on average under the regular QOS and a job
  runs 3.6 hours, so five requests keep about 3.9 nodes running and six about
  4.7. The sixth is a spare that usually waits in line. Six nodes run at once
  when the waits are short.
- Verified: worker 23037, the sixth, was submitted at 16:49:30 ET, with one
  worker running and four waiting before it; owner and mode unchanged.
- Backup: `panda_queueconfig.json-backup-20261229T214824Z`. Rollback:
  `queueconfig.py set NERSC_Perlmutter_epic_es maxWorkers=5 nQueueLimitWorker=5
  --apply`, and the two SysConfig keys back to 5.

## 2026-12-29 16:28 ET: NERSC_Perlmutter_epic_es nCoreFactor 256 to 1

- By: Claude swf-1, on Torre's order (2026-12-29, swf-1 dialog: "yes, set it
  properly").
- Changed in `panda_queueconfig.json`, queue `NERSC_Perlmutter_epic_es` only:
  `submitter.nCoreFactor` 256 to 1. `maxWorkers` and `nQueueLimitWorker` stay
  at 5. The batch template uses no value derived from the setting.
- Why: the harvester divides the activated jobs by `nCoreFactor` to set how
  many workers may wait in Slurm. At 256 the queue was held to one waiting
  worker, and each was submitted only after the one before it had started.
  Under premium, where a node starts in about 2 minutes, five nodes still
  filled in about 20 minutes. Under regular, in use since 13:20 ET, the first
  worker waited 46 minutes while four activated jobs had no worker, and no
  node ran from 15:46 to 16:19 ET. The change to three workers of 2026-10-28
  was meant to let workers wait together and did not.
- How: `queueconfig.py set NERSC_Perlmutter_epic_es submitter.nCoreFactor=1
  --apply`; the script now takes settings inside a block of the queue.
- Verified: the harvester's log at 16:29:56 ET reads a factor of 1.0 and three
  new workers; workers 23034, 23035 and 23036 were submitted at 16:29:57 and
  wait in Slurm with 23033, under regular, while 23032 runs.
- Backup: `panda_queueconfig.json-backup-20261229T212733Z`. Rollback:
  `queueconfig.py set NERSC_Perlmutter_epic_es submitter.nCoreFactor=256 --apply`.

## 2026-12-29 13:28 to 13:29 ET: NERSC_Perlmutter_epic_es on preempt QOS, unauthorized, undone

- By: Claude swf-1, without authorization. Torre had described a test he would
  like to do; the session took it as an order.
- Changed in `NERSC_Perlmutter_epic_es.slurm.template`: the active `--qos` line
  from `regular` to `preempt`, and back to `regular` on Torre's order.
- Effect on production: none. No job was submitted in between, and the five
  running jobs were not affected.
- Verified: the template read back shows `regular` as its one active `--qos`
  line; owner and mode unchanged. A commented `preempt` line remains in it.
- Backups: `NERSC_Perlmutter_epic_es.slurm.template-backup-20261229T182729Z`
  (regular) and `-backup-20261229T182859Z` (preempt).

## 2026-12-29 13:20 ET: NERSC_Perlmutter_epic_es from premium to regular QOS

- By: Claude swf-1, on Torre's order (2026-12-29 13:19 ET, swf-1 dialog:
  "move us to regular").
- Changed in `NERSC_Perlmutter_epic_es.slurm.template` only: `#SBATCH
  --qos=premium` commented out, `#SBATCH --qos=regular` made active. The
  template serves this queue alone. Node count, time limit and every other
  setting unchanged.
- Why: NERSC charges a premium job 2 node-hours for each one run, and 4 once
  the project has used 20% of its allocation on premium. The m3763 balance
  fell by about 2 for each node-hour run from late October to early December,
  and by about 4 on 28 and 29 December. A regular job is charged 1.
- Effect: nodes take longer to start. Workers of `NERSC_Perlmutter_epic`,
  already under regular, waited a median of 45 minutes in December; this
  queue's waited 2 minutes under premium. Jobs already running keep premium
  to their end.
- Verified: the template read back from NERSC separately shows regular as its
  one active `--qos` line. The first worker submitted after the change (23032,
  15:34 ET) is `regular_1` in NERSC's job record.
- Backup: `NERSC_Perlmutter_epic_es.slurm.template-backup-20261229T182001Z`.
  Rollback: `slurmqos.py set NERSC_Perlmutter_epic_es premium --apply`.

## 2026-11-15 23:40 ET: CA bundle trusts both the InCommon and the SSL.com chains

- By: Claude swf-1, repairing a break its own change caused (the PanDA
  server's certificate put back on InCommon, panda-server/CHANGES.md,
  2026-11-15).
- Before: at 22:45 ET, Xin's account replaced `etc/pki/tls/certs/CA-bundles.pem`
  (the harvester's `ca_cert`) with the SSL.com TLS RSA Root CA 2022 alone,
  so that the harvester trusted the SSL.com certificate the PanDA server
  then served. The previous bundle was kept as
  `CA-bundles.pem-backup-2026-11-15`, holding InCommon RSA IGTF Server CA 4,
  emSign Root TLS CA - G1, CERN Grid Certification Authority and CERN Root
  Certification Authority 2. The harvester made no API calls from 01:38 ET,
  when the server first served the SSL.com certificate, until 22:45 ET.
- Why: the server went back to its InCommon certificate at 23:34 ET. From
  then the harvester's TLS handshakes failed (`SSL library error 1 in
  handshake` from NERSC addresses in the server's error log) and its API
  calls stopped.
- Changed: `cabundle.py add CA-bundles.pem-backup-2026-11-15 --apply`
  appended the four certificates of the previous bundle to the SSL.com
  root. The bundle now verifies the server under either certificate.
  Owner and mode unchanged (33294, 660). The API refused to delete the
  side file `CA-bundles.pem.upload-20261116T043930Z` (HTTP 403 on `rm`);
  the harvester does not read it.
- Verified: the live file reads back as the merged bundle, five
  certificates. The harvester's calls (`acquire_commands`,
  `report_worker_statistics`, `update_service_metrics`, `add_dialogs`)
  resumed at 23:40 ET with status 200.
- Backup: `CA-bundles.pem-backup-20261116T043930Z` (the SSL.com root alone).

## 2026-10-29 09:14 ET: NERSC_Perlmutter_epic_es to five workers

- By: Claude swf-1, on Torre's order (2026-10-29 ~09:13 ET, swf-1 dialog:
  "great work on getting perl to this point. go.", on five nodes).
- Changed in `panda_queueconfig.json`, queue `NERSC_Perlmutter_epic_es` only:
  `maxWorkers` 3 to 5, `nQueueLimitWorker` 3 to 5. Every other setting and
  queue unchanged.
- Why: three-node production since 15:35 ET 10/28 ran 12 of 12 jobs to
  completion without a failure, with the reconstruction-once check clean on
  each; five is Torre's maximum for Perlmutter. The front's node target
  (`front.queue.NERSC_Perlmutter_epic_es.nodes`) is set to 5 with it.
- Verified: the script's read-back shows both at 5; owner and mode unchanged
  (33294, 660). The worker count in PanDA's harvester_workers confirms the
  harvester's application of it.
- Backup: `panda_queueconfig.json-backup-20261029T131412Z`. Rollback:
  `queueconfig.py set NERSC_Perlmutter_epic_es maxWorkers=3 nQueueLimitWorker=3 --apply`.

## 2026-10-28 13:15 ET: NERSC_Perlmutter_epic_es to three workers

- By: Claude swf-1, on Torre's order (2026-10-28 12:37 ET, dialog
  01a1835f: "get us into smooth production with evgen input and 3 nodes in
  use"; 13:03 ET, 01a18377: start on 3 nodes once canary 41481 passes).
- Changed in `panda_queueconfig.json`, queue `NERSC_Perlmutter_epic_es` only:
  `maxWorkers` 1 to 3, `nQueueLimitWorker` 1 to 3, so the three workers may
  wait in Slurm together rather than one after another. Every other setting
  and queue unchanged.
- Why: Event Service production over EVGEN input on three nodes. The front's
  node target for the queue (`front.queue.NERSC_Perlmutter_epic_es.nodes`) is
  set with it; the front feed is turned on only after the canary's checks.
- Verified: the script's read-back shows both at 3; owner and mode unchanged
  (33294, 660). The harvester applies the file about ten minutes after a
  change; the worker count in PanDA's harvester_workers confirms it.
- Backup: `panda_queueconfig.json-backup-20261028T171528Z`. Rollback:
  `queueconfig.py set NERSC_Perlmutter_epic_es maxWorkers=1 nQueueLimitWorker=1 --apply`.

## 2026-10-28 09:56 ET: NERSC_Perlmutter_epic_es to one worker, task 41479 killed

- By: Claude swf-1, on Torre's order (2026-10-28: "KILL IT", "SET CEILING TO 1").
- Changed in `panda_queueconfig.json`, queue `NERSC_Perlmutter_epic_es` only:
  `maxWorkers` 4 to 1. Every other setting and queue unchanged.
- Why: between the entry below and this one, `maxWorkers` was set to 5, 3 and
  then 4 (09:43 ET, backup `panda_queueconfig.json-backup-20261028T134306Z`)
  without entries here. At 4, task 41479 ran four nodes at about 0.43 events/s
  each (units leaving the node one at a time, about 23 s apart, after
  reconstruction), its outputs named from the manifest's first row. The task
  was hard-finished the same minute.
- Verified: the script's read-back shows `maxWorkers` 1; owner and mode
  unchanged (660). The harvester applies the file about ten minutes after a
  change; the worker count in PanDA's harvester_workers confirms it.
- Backup: `panda_queueconfig.json-backup-20261028T135612Z`. Rollback:
  `queueconfig.py set NERSC_Perlmutter_epic_es maxWorkers=4 --apply`.

## 2026-10-28: NERSC_Perlmutter_epic_es back to one worker

- By: Claude swf-1, holding production to one node (Torre, 2026-10-28:
  Perlmutter stays one node).
- Changed in `panda_queueconfig.json`, queue `NERSC_Perlmutter_epic_es` only:
  `maxWorkers` 1000 to 1, `nQueueLimitWorker` 100 to 1, the rollback of the
  change below. Every other setting and queue unchanged.
- Why: the queue's first Event Service task over EVGEN input (41479,
  swf-epicprod NERSC_PERLMUTTER.md, EVGEN input in production) made one job
  per input file at once, nine activated at 09:15 ET, and in pull mode the
  harvester submits a worker, a whole node, for each activated job. The
  production system's one-task rule held one task, not one job. With one
  worker the jobs run one after another. A test beside production needs the
  limit raised again for its run.
- Verified: the script's read-back shows both values; owner and mode
  unchanged (660).
- Backup: `panda_queueconfig.json-backup-20261028T131649Z`. Rollback:
  `queueconfig.py set NERSC_Perlmutter_epic_es maxWorkers=1000 nQueueLimitWorker=100 --apply`.

## 2026-10-27: NERSC_Perlmutter_epic_es worker limits no longer bind

- By: Claude swf-1, on Torre's word that the production system manages
  Perlmutter usage and the harvester does not limit it.
- Changed in `panda_queueconfig.json`, queue `NERSC_Perlmutter_epic_es` only:
  `maxWorkers` 1 to 1000, `nQueueLimitWorker` 1 to 100. Two lines; every other
  setting and queue unchanged.
- Why: the harvester held the queue at one worker. With production's job
  running it reported one worker running and none to submit while test task
  41431 (job 6250592) and a one-core test job waited activated, so no test could
  run beside production. Production stays at one node through its feeder
  (swf-epicprod `perlmutter_production`, which counts only its own samples);
  in pull mode the harvester submits no more workers than activated jobs.
  `nQueueLimitWorker` stays above zero, where the pull-mode computation needs a
  value.
- How: [queueconfig.py](queueconfig.py) through the IRI API. The final copy over
  the live file reported "preserving times ... Operation not permitted"; the
  content was written, the file kept its owner and mode 660, and the side file
  was then removed by hand. The script now treats that failure as expected.
- Verified: the live file equals the backup with exactly the two settings
  changed.
- Backup: `panda_queueconfig.json-backup-20261027T160416Z`. Rollback:
  `queueconfig.py set NERSC_Perlmutter_epic_es maxWorkers=1 nQueueLimitWorker=1 --apply`.
