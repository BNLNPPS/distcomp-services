#!/usr/bin/env python3
"""Run commands on a harvester host as the harvester account.

The route to pandaharvester01 and osgsub01 for every command, test and log
read. The commands arrive on the host as a script on standard input, so they
need no extra quoting, and run as atlpan, the account Harvester itself runs
under. Harvester's tokens, proxy and HTCondor jobs belong to that account.

    on_harvester.py pandaharvester01 'condor_q -totals'
    on_harvester.py pandaharvester01 < script.sh
    on_harvester.py osgsub01 --root 'restart after the config change' 'systemctl restart ...'

--root runs as root and takes the reason. It is for what only root can do: a
service, a file under /etc, an ownership. HTCondor client commands and the
token directory are refused under it: an HTCondor tool started by root drops
to the condor account, cannot open Harvester's tokens, and reports its own
failure as an authentication failure at the site.

Tokens are masked in the output. The exit code is the remote script's; 2 is a
refusal by this program.
"""

import argparse
import re
import subprocess
import sys

ACCOUNT = 'atlpan'
GATEWAY = 'wenauseic@ssh.sdcc.bnl.gov'
# The gateway's ssh does not know StrictHostKeyChecking=accept-new.
ROUTES = {
    'pandaharvester01': ['ssh', '-A', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
                         '-o', 'StrictHostKeyChecking=accept-new', GATEWAY,
                         "ssh -o BatchMode=yes -o ConnectTimeout=15 -o StrictHostKeyChecking=no "
                         "pandaharvester01 '{command}'"],
    'osgsub01': ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', 'osgsub01', '{command}'],
}
# sudo on these hosts grants root only, so the account is entered from root.
AS_ACCOUNT = f'sudo -n runuser -u {ACCOUNT} -- bash -s'
AS_ROOT = 'sudo -n bash -s'
ENTER_ACCOUNT = (f'[ "$(id -un)" = {ACCOUNT} ] || {{ echo "not running as {ACCOUNT}" >&2; exit 97; }}\n'
                 f'export HOME=$(getent passwd {ACCOUNT} | cut -d: -f6); cd "$HOME" || exit 97\n')
TOKEN = re.compile(r'eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]*')
NOT_AS_ROOT = (
    (re.compile(r'\bcondor_(?!config_val\b|reconfig\b|restart\b|on\b|off\b|master\b)\w+'), 'an HTCondor client command'),
    (re.compile(r'/tokens?/'), "Harvester's token directory"),
)


class Refused(Exception):
    """The request is not one this route runs."""


def check_root(script):
    """Raise Refused when a root script holds work that belongs to the account."""
    for pattern, what in NOT_AS_ROOT:
        found = pattern.search(script)
        if found:
            raise Refused(f'{what} ({found.group(0)}) does not run as root: drop --root and it runs as {ACCOUNT}')


def run(host, script, root_reason=None, timeout=120):
    """Run a bash script on the host; returns the CompletedProcess, output merged and tokens masked."""
    if host not in ROUTES:
        raise Refused(f'unknown host {host}: {", ".join(ROUTES)}')
    if not script.strip():
        raise Refused('no command given')
    if root_reason is None:
        command, body = AS_ACCOUNT, ENTER_ACCOUNT + script
    else:
        if not root_reason.strip():
            raise Refused('--root takes the reason')
        check_root(script)
        command, body = AS_ROOT, script
    argv = [part.replace('{command}', command) for part in ROUTES[host]]
    done = subprocess.run(argv, input=body, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          universal_newlines=True, errors='replace', timeout=timeout)
    done.stdout = TOKEN.sub('<token>', done.stdout)
    return done


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('host', choices=sorted(ROUTES))
    parser.add_argument('command', nargs='?', help='a bash command line (default: a script on standard input)')
    parser.add_argument('--root', metavar='REASON', help=f'run as root instead of {ACCOUNT}, for this reason')
    parser.add_argument('--timeout', type=int, default=120, help='seconds (default 120)')
    args = parser.parse_args()
    if args.command is None and sys.stdin.isatty():
        parser.error('give a command, or a script on standard input')
    script = args.command if args.command is not None else sys.stdin.read()
    try:
        done = run(args.host, script, args.root, args.timeout)
    except Refused as refusal:
        print(f'on_harvester: {refusal}', file=sys.stderr)
        return 2
    except subprocess.TimeoutExpired:
        print(f'on_harvester: no answer from {args.host} in {args.timeout} s', file=sys.stderr)
        return 124
    if args.root is not None:
        print(f'# as root on {args.host}: {args.root}', file=sys.stderr)
    sys.stdout.write(done.stdout)
    return done.returncode


if __name__ == '__main__':
    sys.exit(main())
