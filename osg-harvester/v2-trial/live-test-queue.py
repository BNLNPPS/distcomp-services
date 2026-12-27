#!/usr/bin/env python3
"""Set the production Harvester's entry for the test queue offline, or online
again (V2_TRIAL.md). Run as root on osgsub01. The value is the only text that
changes; a dated copy of the file is made first, and the Harvester reads the
new file at its next configuration update, without a restart.

    live-test-queue.py offline|online
"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import sys

CONFIG = Path('/opt/harvester/etc/panda/panda_queueconfig.json')
QUEUE = 'BNL_OSG_PanDA_pilotest'


def main():
    if sys.argv[1:] not in (['offline'], ['online']):
        raise SystemExit(__doc__)
    status = sys.argv[1]
    text = CONFIG.read_text()
    before = json.loads(text)
    changed, found = re.subn(rf'("{QUEUE}"\s*:\s*{{\s*"queueStatus"\s*:\s*)"\w+"',
                             rf'\1"{status}"', text)
    after = json.loads(changed)
    expected = dict(before, **{QUEUE: dict(before[QUEUE], queueStatus=status)})
    if found != 1 or after != expected:
        raise SystemExit('the entry was not found exactly once; nothing changed')
    if after == before:
        raise SystemExit(f'{QUEUE} is already {status}')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup = CONFIG.with_name(f'{CONFIG.name}.before-v2-trial-{stamp}')
    shutil.copy2(CONFIG, backup)
    new = CONFIG.with_name(CONFIG.name + '.new')
    new.write_text(changed)
    shutil.copystat(CONFIG, new)
    os.chown(new, CONFIG.stat().st_uid, CONFIG.stat().st_gid)
    os.utime(new)
    new.replace(CONFIG)
    print(f'{QUEUE}: {before[QUEUE]["queueStatus"]} -> {status}; previous file {backup}')


if __name__ == '__main__':
    main()
