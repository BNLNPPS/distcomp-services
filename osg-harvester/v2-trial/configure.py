#!/usr/bin/env python3
"""Write the configuration of the Harvester version 2 trial on osgsub01.

Run on osgsub01 as atlpan (V2_TRIAL.md). The trial's files are derived from
the production Harvester's, each difference being one named change below; a
change that no longer matches the production file stops the script. Production
files are only read. A second run rewrites the trial's files and keeps the
database password.

    configure.py [--no-waiting-constraint] [--relay]
"""
import argparse
import json
import os
import re
import secrets
from pathlib import Path

LIVE = Path('/opt/harvester/etc/panda')
COMMON = Path('/var/data/atlpan/harvester_common')
TRIAL = Path('/var/data/atlpan/harvester-v2')
VENV = TRIAL / 'venv'
ETC = VENV / 'etc/panda'
SITE_PACKAGES = VENV / 'lib/python3.11/site-packages'
PILOT = TRIAL / 'pilot'
LOG = TRIAL / 'log'
NATIVE = COMMON / 'native-osg-epic5-es-a478c31'
PRODUCTION_QUEUE = 'BNL_OSG_PanDA_1'
QUEUE = 'BNL_OSG_PanDA_pilotest'
HARVESTER_ID = 'BNL_osg_harvester_v2_trial'
IMAGE = '/cvmfs/singularity.opensciencegrid.org/eicweb/eic_xl:26.12.1-stable'
LOG_NAME = 'harvester-v2-trial'
MAX_PILOTS, MAX_WAITING = 10, 5


def replace(text, pattern, value, count=1):
    """Replace exactly ``count`` matches, or stop."""
    text, found = re.subn(pattern, lambda _: value, text, flags=re.M)
    if found != count:
        raise SystemExit(f'{pattern!r}: {found} matches in the production file, {count} expected')
    return text


def write(path, text, mode=0o644):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    os.fchmod(descriptor, mode)
    with os.fdopen(descriptor, 'w') as handle:
        handle.write(text)
    print('wrote', path)


def section(text, name):
    """The start and end of a section's body."""
    head = re.search(rf'^\[{name}\]\s*$', text, re.M)
    if not head:
        raise SystemExit(f'no [{name}] section in the production file')
    following = re.search(r'^\[', text[head.end():], re.M)
    return head.end(), head.end() + following.start() if following else len(text)


def set_in(text, name, key, value):
    start, end = section(text, name)
    body = replace(text[start:end], rf'^{key}[ \t]*=.*(?:\n[ \t]+\S.*)*$', f'{key} = {value}')
    return text[:start] + body + text[end:]


def harvester_cfg():
    text = (LIVE / 'panda_harvester.cfg').read_text()
    target = ETC / 'panda_harvester.cfg'
    password = None
    if target.exists():
        found = re.search(r'^password = (\S+)$', target.read_text(), re.M)
        password = found and found.group(1)
    for name, key, value in (
            ('master', 'harvester_id', HARVESTER_ID),
            ('master', 'debugger_port', '19551'),
            ('db', 'user', 'harvester_v2'),
            ('db', 'password', password or secrets.token_hex(20)),
            ('db', 'schema', 'HARVESTER_V2'),
            ('qconf', 'queueList', '\n ' + QUEUE),
            ('frontend', 'portNumber', '26081'),
            ('apfmon', 'active', 'False'),
            ('service_monitor', 'pidfile', str(LOG / 'panda_harvester.pid'))):
        text = set_in(text, name, key, value)
    # version 2 has no fifo; its monitor settings are production's others
    start, end = section(text, 'fifo')
    text = text[:text.rindex('[fifo]', 0, start)] + text[end:]
    start, end = section(text, 'monitor')
    body = re.sub(r'^(fifo\w+|historyMaxAgeFloor)[ \t]*=.*\n', '', text[start:end], flags=re.M)
    write(target, text[:start] + body + text[end:], 0o600)


def queue_config(waiting_constraint):
    live = json.loads((LIVE / 'panda_queueconfig.json').read_text())
    template = live['production.pull']
    template['submitter'].update(
        logDir='/var/data/atlpan/condor_logs/' + LOG_NAME,
        logBaseURL='https://osgsub01.sdcc.bnl.gov/condor_logs/' + LOG_NAME)
    queue = live[PRODUCTION_QUEUE]
    queue.update(maxWorkers=MAX_PILOTS, maxNewWorkersPerCycle=MAX_PILOTS,
                 nQueueLimitWorker=MAX_WAITING, nQueueLimitWorkerMin=MAX_WAITING,
                 nQueueLimitWorkerMax=MAX_WAITING)
    queue['submitter'].update(templateFile=str(PILOT / 'submit.sdf'),
                              executableFile=str(NATIVE / 'epic-native-pilot.sh'))
    queue['monitor'].pop('fifoCheckInterval', None)
    constraint = queue['monitor'].pop('waitingWorkersConstraint')
    if waiting_constraint:
        queue['monitor']['waitingWorkersConstraint'] = replace(constraint, PRODUCTION_QUEUE, QUEUE)
    write(ETC / 'panda_queueconfig.json',
          json.dumps({'production.pull': template, QUEUE: queue}, indent=4) + '\n')


def pilot_files():
    """The production template and its two files that name the queue."""
    text = (COMMON / 'submit_pilot2_pull_bnl_osg.sdf').read_text()
    text = replace(text, r'^request_cpus = \{nCoreTotal\}$', 'request_cpus = 1')
    text = replace(text, r'ATHENA_PROC_NUMBER=\{nCoreTotal\}', 'ATHENA_PROC_NUMBER=1')
    text = replace(text, r'/cvmfs/singularity\.opensciencegrid\.org/eicweb/eic_xl:[\w.-]+', IMAGE, 3)
    text = replace(text, r'^\+EpicprodImageReady = False$', '+EpicprodImageReady = True')
    text = replace(text, r'^\+EpicprodImagePolicyFile = .*\n', '')
    for name in ('queue-runtime-policy.json', 'queuedata-source.json'):
        text = replace(text, re.escape(str(NATIVE / name)), str(PILOT / name))
    write(PILOT / 'submit.sdf', text)

    policy = json.loads((NATIVE / 'queue-runtime-policy.json').read_text())
    policy['queues'] = {QUEUE: policy['queues'][PRODUCTION_QUEUE]}
    write(PILOT / 'queue-runtime-policy.json', json.dumps(policy, indent=2) + '\n')
    data = json.loads((NATIVE / 'queuedata-source.json').read_text())
    named = [key for key, value in data.items() if value == PRODUCTION_QUEUE]
    if 'nickname' not in named and 'panda_queue' not in named:
        raise SystemExit('the production queue data does not name its queue')
    data.update({key: QUEUE for key in named})
    if PRODUCTION_QUEUE in json.dumps(data):
        raise SystemExit('the trial queue data still names the production queue')
    write(PILOT / 'queuedata-source.json', json.dumps(data, indent=4) + '\n')


def service_files(relay):
    text = (LIVE / 'panda_common.cfg').read_text()
    text = replace(text, r'^logdir\s*=.*$', f'logdir={LOG}')
    text = replace(text, r'^rotating_policy\s*=.*$', 'rotating_policy=size')
    text = replace(text, r'^rotating_max_size\s*=.*$', 'rotating_max_size=200')
    text = replace(text, r'^rotating_backup_count\s*=.*$', 'rotating_backup_count=3')
    write(ETC / 'panda_common.cfg', text)
    write(ETC / 'panda_harvester-uwsgi.ini', (LIVE / 'panda_harvester-uwsgi.ini').read_text())
    settings = 'include : /etc/condor/condor_config\n'
    if relay:
        for name in ('SCHEDD_ADDRESS_FILE', 'SCHEDD_DAEMON_AD_FILE'):
            path = TRIAL / 'relay' / name.lower()
            if not path.exists():
                raise SystemExit(f'{path} is missing: run schedd_relay.py write first')
            settings += f'{name} = {path}\n'
    write(ETC / 'condor_config', settings)
    write(VENV / 'etc/sysconfig/panda_harvester_env', ''.join(f'{line}\n' for line in (
        f'VIRTUAL_ENV={VENV}', 'userName=atlpan', 'groupName=zp',
        'uwsgiSocket="127.0.0.1:3335"', f'PANDA_HOME={VENV}', 'TZ=UTC',
        f'SITE_PACKAGES_PATH={SITE_PACKAGES}',
        f'PYTHONPATH={SITE_PACKAGES}/pandacommon:{SITE_PACKAGES}',
        f'LOG_DIR="{LOG}"', f'PIDFILE="{LOG}/panda_harvester.pid"',
        f'UWSGI_FIFO="{LOG}/uwsgi-panda_harvester.fifo"',
        f'CONDOR_CONFIG={ETC}/condor_config')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-waiting-constraint', action='store_true',
                        help='leave out waitingWorkersConstraint (the last test)')
    parser.add_argument('--relay', action='store_true',
                        help='reach the schedd through schedd_relay.py (the failed query test)')
    args = parser.parse_args()
    for folder in (PILOT, LOG, Path('/var/data/atlpan/condor_logs') / LOG_NAME):
        folder.mkdir(exist_ok=True)
    harvester_cfg()
    queue_config(not args.no_waiting_constraint)
    pilot_files()
    service_files(args.relay)


if __name__ == '__main__':
    main()
