#!/usr/bin/env python3
"""Read or change the NERSC QOS a queue's Slurm jobs are submitted under, in
the queue's batch template, through the NERSC IRI API (README.md, Access).

    slurmqos.py show <queue>
    slurmqos.py set <queue> <qos>            # dry run
    slurmqos.py set <queue> <qos> --apply

The template is the queue's `templateFile` in panda_queueconfig.json. One
`#SBATCH --qos=` line is active; the others are commented out with `##SBATCH`.
A change comments out the active line and makes the first commented line of the
new QOS active, or adds one after it. The file is backed up beside itself,
written in place so that it keeps its owner and mode, and read back. The
harvester reads the template for each worker it submits, so a change applies to
the next submission without a restart; submitted and running jobs keep their QOS.
"""
import argparse
import datetime
import difflib
import json
import re
import sys

from queueconfig import LIVE, Iri

ACTIVE = re.compile(r'#SBATCH\s+--qos=(\S+)\s*$')


def active_qos(text):
    return [m.group(1) for m in map(ACTIVE.match, text.split('\n')) if m]


def edit_text(text, qos):
    lines = text.split('\n')
    at = [i for i, line in enumerate(lines) if ACTIVE.match(line)]
    if len(at) != 1:
        raise SystemExit(f'ERROR: {len(at)} active --qos lines, not one')
    lines[at[0]] = '#' + lines[at[0]]
    commented = [i for i, line in enumerate(lines)
                 if re.match(r'##+SBATCH\s+--qos=' + re.escape(qos) + r'\s*$', line)]
    if commented:
        lines[commented[0]] = '#' + lines[commented[0]].lstrip('#')
    else:
        lines.insert(at[0] + 1, f'#SBATCH --qos={qos}')
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', choices=('show', 'set'))
    ap.add_argument('queue')
    ap.add_argument('qos', nargs='?', choices=('regular', 'premium', 'preempt', 'debug'))
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()

    iri = Iri()
    config = json.loads(iri.read(LIVE))
    if args.queue not in config:
        raise SystemExit(f'ERROR: no queue {args.queue}; queues: {sorted(config)}')
    path = config[args.queue]['submitter']['templateFile']
    sharing = [q for q, c in config.items()
               if isinstance(c, dict) and (c.get('submitter') or {}).get('templateFile') == path]
    before_stat, text = iri.stat(path), iri.read(path)
    print(json.dumps({'template': path, 'queues': sharing, 'qos': active_qos(text)}))
    if args.action == 'show':
        return
    if not args.qos:
        raise SystemExit('ERROR: name the QOS')
    if sharing != [args.queue]:
        raise SystemExit(f'ERROR: the template serves {sharing}, not {args.queue} alone')
    if active_qos(text) == [args.qos]:
        print('no change')
        return
    new_text = edit_text(text, args.qos)
    if active_qos(new_text) != [args.qos]:
        raise SystemExit('ERROR: the edit does not leave the new QOS as the one active line')
    print('\n'.join(line for line in difflib.unified_diff(text.split('\n'), new_text.split('\n'), lineterm='', n=0)))
    if not args.apply:
        return
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    if iri.stat(path) != before_stat or iri.read(path) != text:
        raise SystemExit('ERROR: the template changed since it was read; nothing written')
    backup, side = f'{path}-backup-{stamp}', f'{path}.upload-{stamp}'
    iri.copy(path, backup)
    if iri.read(backup) != text:
        raise SystemExit(f'ERROR: backup {backup} does not match the template; nothing else written')
    iri.upload(side, new_text)
    if iri.read(side) != new_text:
        raise SystemExit(f'ERROR: the uploaded {side} does not match the edit; template untouched')
    try:
        iri.copy(side, path)
    except SystemExit as e:
        # The API's cp preserves times, which only the file's owner may set;
        # the content is written first. The read-back below decides.
        if 'preserving times' not in str(e):
            raise
    after, after_stat = iri.read(path), iri.stat(path)
    if after != new_text:
        raise SystemExit(f'ERROR: the template does not read the edit; restore from {backup}')
    print(json.dumps({'backup': backup, 'qos': active_qos(after),
                      'owner_mode_before': [before_stat.get(k) for k in ('uid', 'gid', 'mode')],
                      'owner_mode_after': [after_stat.get(k) for k in ('uid', 'gid', 'mode')]}))
    try:
        iri.remove(side)
    except SystemExit as e:
        print(f'side file {side} left in place: {e}', file=sys.stderr)


if __name__ == '__main__':
    sys.exit(main())
