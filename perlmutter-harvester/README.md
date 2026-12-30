# Perlmutter harvester

The harvester `Perlmutter_test_1` serves the ePIC queues at NERSC Perlmutter
(`NERSC_Perlmutter_epic`, `NERSC_Perlmutter_epic_es` and the test and GPU
queues). It runs on a Perlmutter login node from the installation
`/global/common/software/m3763/panda-harvester`, under the account that
operates it, and submits Slurm jobs in the `m3763` allocation. Its queue
configuration is `etc/panda/panda_queueconfig.json` there, with the Slurm
templates and wrappers beside it. Changes are logged in [CHANGES.md](CHANGES.md).

## Access

The installation's configuration directory and its files belong to the group
`m3763` with group read and write. Any `m3763` member reaches them through the
NERSC IRI API (`https://api.iri.nersc.gov`, filesystem endpoints on the
resource `common`) with that member's IRI token. On `pandaserver02` the token
of an `m3763` member is refreshed daily into
`/data/wguan2/hpc_tokens/nersc_iri_config.yaml`; scripts read it from that file
each use and never print it.

The harvester reports to the PanDA server, where its state can be read without
NERSC access: per-queue worker counts (`harvester_worker_stats`, including the
workers it intends to submit, `to_submit`), its messages (`harvester_dialogs`),
its metrics and its API calls (`panda-api_harvester.log` on `pandaserver01`).

## CA bundle

The harvester verifies the PanDA server against `ca_cert`,
`etc/pki/tls/certs/CA-bundles.pem` in the installation. Since 2026-11-15 it
holds the InCommon IGTF chain, the SSL.com root and the CERN CAs, so it
verifies the server under either issuer. [cabundle.py](cabundle.py) shows
the bundle's certificates and adds those of another file in the same
directory (`cabundle.py add <file> --apply`), keeping a dated backup beside
it. The harvester reads the file on each call, so a change applies without
a restart.

## Queue settings

[queueconfig.py](queueconfig.py) reads a queue's settings and changes them:

```
queueconfig.py show NERSC_Perlmutter_epic_es
queueconfig.py set NERSC_Perlmutter_epic_es maxWorkers=1000 --apply
queueconfig.py set NERSC_Perlmutter_epic_es submitter.nCoreFactor=1 --apply
```

A change edits only the named settings in place (the file mixes tabs and
spaces and is not re-serialized), keeps a dated backup
`panda_queueconfig.json-backup-<UTC stamp>` beside the file, uploads the edit
to a side file and copies it over the live file in place, so the live file
keeps its owner and mode, and reads it back against the edit. The API's copy
also tries to carry the timestamps, which only the owner may set; that failure
is expected and the read-back decides. The harvester rereads the file within
minutes (its `qconf` check interval).

## Slurm QOS

The QOS a queue's jobs run under, which sets their charge and their priority,
is the `#SBATCH --qos=` line of the queue's batch template (`templateFile` in
the queue configuration). [slurmqos.py](slurmqos.py) reads and changes it with
the same backup, in-place write and read-back:

```
slurmqos.py show NERSC_Perlmutter_epic_es
slurmqos.py set NERSC_Perlmutter_epic_es regular --apply
```

A change applies to the next job submitted. NERSC's charge factors are at
https://docs.nersc.gov/jobs/policy/.

## Node count

The production system, not the harvester, decides how much runs: the
production feeder adds work, and the queue registry closes a queue at its
allocation floor. In pull mode the harvester keeps at most as many workers
waiting in Slurm as there are activated jobs divided by the submitter's
`nCoreFactor`, and at least one while any job is activated
(`worker_adjuster.py`). `nCoreFactor` therefore states how many jobs one worker
serves: 1 on `NERSC_Perlmutter_epic_es`, where a job holds a whole node. A
larger value there makes nodes wait in Slurm one after another. `maxWorkers`
bounds the workers in all and `nQueueLimitWorker` those waiting; both are 11 on
that queue, for a production target of ten nodes with one more request in
line.
