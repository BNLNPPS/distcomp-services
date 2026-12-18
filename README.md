# distcomp-services

Procedures and change records for the distributed computing services hosted at BNL for ePIC: the PanDA server and JEDI, harvester, iDDS and the CRIC configuration. Each service has a directory holding its standing procedures and its change log. Directories for harvester, iDDS and CRIC are added with their first documents.

| Service | Host | Documents |
|---|---|---|
| PanDA server and JEDI | `pandaserver01.sdcc.bnl.gov` | [panda-server/UPGRADE.md](panda-server/UPGRADE.md), [panda-server/CHANGES.md](panda-server/CHANGES.md) |
| harvester | `pandaharvester01.sdcc.bnl.gov` | [harvester/CHANGES.md](harvester/CHANGES.md) |
| OSG harvester | `osgsub01.sdcc.bnl.gov` | [osg-harvester/README.md](osg-harvester/README.md), [osg-harvester/CHANGES.md](osg-harvester/CHANGES.md) |
| Perlmutter harvester | NERSC Perlmutter login node | [perlmutter-harvester/README.md](perlmutter-harvester/README.md), [perlmutter-harvester/CHANGES.md](perlmutter-harvester/CHANGES.md) |
| PanDA monitor | `pandamon01.sdcc.bnl.gov` | [panda-monitor/CHANGES.md](panda-monitor/CHANGES.md) |
| ePIC pilot builds | the canary directory in `/cvmfs/eic.opensciencegrid.org/panda/pilot/` | [pilot/CHANGES.md](pilot/CHANGES.md) |

## Commands on the harvester hosts

Every command, test and log read on `pandaharvester01` and `osgsub01` goes through [`bin/on_harvester.py`](bin/on_harvester.py), which runs it as `atlpan`, the account Harvester runs under:

```bash
bin/on_harvester.py pandaharvester01 'condor_q -totals'
bin/on_harvester.py osgsub01 < script.sh
bin/on_harvester.py osgsub01 --root 'reason' 'systemctl status panda_harvester-uwsgi'
```

The login account's `sudo` on these hosts grants root only. An HTCondor client started by root drops to the `condor` account, cannot open Harvester's CE tokens, and reports "Failed to authenticate using SCITOKENS", the same message a fault at the site produces. `--root` takes a reason and refuses HTCondor client commands and the token directory.

When a compute element fails to authenticate, read the reason from `condor_ping -debug` with `_condor_TOOL_DEBUG=D_SECURITY:2`, and run the same test against a BNL compute element as a control. "Found a SciToken to use" shows that the test opened its token; "err 10:certificate has expired" means that the host certificate of the compute element has expired.

On swf-testbed, the Claude Code hook `harvester_route_guard.py` (tjconfig, `computers/common/claude-hooks/`) refuses a direct `ssh` to either host from a session.

## Conventions

- A procedure document is standing and revised in place.
- A pending change is planned in the service's procedure document and circulated to PanDA operations at BNL and the maintainers of the software for comment before execution.
- Every change to a service is logged in the service's `CHANGES.md`, newest first: the date, the role that made the change, what changed (package versions with commits, configuration files with the motivation), how it was verified, and the rollback copy. The log is the shared view of the service's state.
- Every change to PanDA code (server, JEDI, pilot, harvester, monitor) also goes upstream as a pull request; each service's record tracks every local change to its pull request, and one without a merged pull request is marked outstanding.
- Plain Markdown, no build. Changes by direct commit or pull request.

Maintained by PanDA operations at BNL and the operators of the ePIC production system.
