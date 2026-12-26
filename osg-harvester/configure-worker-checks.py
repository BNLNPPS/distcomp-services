#!/usr/bin/env python3
"""Set how osgsub01's Harvester checks and counts its pilots (CHANGES.md, 2026-12-26).

[monitor]    fifoEnable = False, checkInterval = 60, sleepTime = 10: every active
             pilot is checked from the database once a minute. There is no
             second list, so a pilot cannot drop out of the checks, and a
             pause, a restart or a reboot loses nothing.
[submitter]  queueLockInterval = 300: a queue locked by a submission cycle that
             a restart cut short is taken up after 5 minutes, not 15.
queue        monitor.waitingWorkersConstraint of BNL_OSG_PanDA_1: the pilots
             counted against the waiting limit are those waiting in HTCondor
             that have never started, since the submit template lets a pilot
             start once (patch waiting-from-schedd).

Run on osgsub01 as root; without --apply it prints the differences. --apply
keeps a dated copy beside each file. Harvester reads both files at its start.
"""

import argparse
import datetime
import difflib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

QUEUE = "BNL_OSG_PanDA_1"
CONSTRAINT = 'regexp("(^| )-q BNL_OSG_PanDA_1( |$)", Args) && NumJobStarts == 0'
SETTINGS = {
    "monitor": {"fifoEnable": "False", "checkInterval": "60", "sleepTime": "10"},
    "submitter": {"queueLockInterval": "300"},
}


def set_ini(text, section, key, value):
    match = re.search(r"(?ms)^\[" + re.escape(section) + r"\][^\n]*\n(.*?)(?=^\[|\Z)", text)
    if not match:
        raise ValueError(f"missing [{section}]")
    body = match.group(1)
    assignment = re.compile(r"(?m)^" + re.escape(key) + r"[ \t]*=[^\n]*")
    found = len(assignment.findall(body))
    if found > 1:
        raise ValueError(f"duplicate [{section}] {key}")
    line = f"{key} = {value}"
    body = assignment.sub(line, body) if found else body.rstrip() + "\n" + line + "\n\n"
    return text[: match.start(1)] + body + text[match.end(1):]


def write(path, content, stamp):
    backup = path.with_name(f"{path.name}.before-worker-checks-{stamp}")
    shutil.copy2(path, backup)
    stat = path.stat()
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".")
    with os.fdopen(fd, "w") as out:
        out.write(content)
    os.chmod(temporary, stat.st_mode & 0o7777)
    os.chown(temporary, stat.st_uid, stat.st_gid)
    os.replace(temporary, path)
    print(f"written {path}; before: {backup}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("/opt/harvester"))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    cfg = args.root / "etc/panda/panda_harvester.cfg"
    queues = args.root / "etc/panda/panda_queueconfig.json"

    text = cfg.read_text()
    for section, values in SETTINGS.items():
        for key, value in values.items():
            text = set_ini(text, section, key, value)
    data = json.loads(queues.read_text())
    data[QUEUE]["monitor"]["waitingWorkersConstraint"] = CONSTRAINT
    changes = {cfg: text, queues: json.dumps(data, indent=4) + ("\n" if queues.read_text().endswith("\n") else "")}

    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for path, content in changes.items():
        before = path.read_text()
        if before == content:
            print(f"{path}: already set")
            continue
        print("".join(difflib.unified_diff(before.splitlines(True), content.splitlines(True), str(path), "new", n=0)))
        if args.apply:
            write(path, content, stamp)


if __name__ == "__main__":
    main()
