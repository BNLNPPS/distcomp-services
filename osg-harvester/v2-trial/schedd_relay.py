#!/usr/bin/env python3
"""A relay between the Harvester version 2 trial and the host's schedd.

Run on osgsub01 as atlpan (V2_TRIAL.md, "Failed query"). The trial's HTCondor
configuration names the relay's address files, so that its connections to the
schedd can be interrupted without touching the schedd or the production
Harvester. A stopped relay (kill -STOP) accepts connections and does not
answer; an ended relay refuses them.

Queries pass through the relay, submissions do not: HTCondor's local
authentication (FS) includes the server's address. Submission recovers when the
address files are replaced by the schedd's own, without a restart.

    schedd_relay.py write FOLDER    write the address files, print the settings
    schedd_relay.py run FOLDER      relay until ended; its pid is in FOLDER/relay.pid
"""
import asyncio
import os
import re
import subprocess
import sys
from pathlib import Path

HOST, PORT = '127.0.0.1', 19618
NAMES = ('SCHEDD_ADDRESS_FILE', 'SCHEDD_DAEMON_AD_FILE')


def value(name):
    done = subprocess.run(['condor_config_val', name], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def target():
    """The schedd's address and port, from its address file."""
    first = Path(value('SCHEDD_ADDRESS_FILE')).read_text().splitlines()[0]
    found = re.match(r'<([\d.]+):(\d+)\?', first)
    if not found:
        raise SystemExit(f'no address in {first!r}')
    return found.group(1), int(found.group(2))


def write(folder):
    host, port = target()
    folder.mkdir(exist_ok=True)
    for name in NAMES:
        text = Path(value(name)).read_text()
        for separator in (':', '-'):
            text = text.replace(f'{host}{separator}{port}', f'{HOST}{separator}{PORT}')
        if f'{HOST}:{PORT}' not in text or host + ':' in text:
            raise SystemExit(f'{name}: the address was not replaced')
        path = folder / name.lower()
        path.write_text(text)
        print(f'{name} = {path}')


async def pump(reader, writer):
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except OSError:
        pass
    finally:
        writer.close()


async def relay(folder):
    host, port = target()

    async def connected(reader, writer):
        try:
            far_reader, far_writer = await asyncio.open_connection(host, port)
        except OSError as error:
            print('schedd not reached:', error, flush=True)
            writer.close()
            return
        await asyncio.gather(pump(reader, far_writer), pump(far_reader, writer))

    server = await asyncio.start_server(connected, HOST, PORT)
    (folder / 'relay.pid').write_text(f'{os.getpid()}\n')
    print(f'{HOST}:{PORT} to {host}:{port}', flush=True)
    async with server:
        await server.serve_forever()


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] not in ('write', 'run'):
        raise SystemExit(__doc__)
    place = Path(sys.argv[2])
    if sys.argv[1] == 'write':
        write(place)
    else:
        asyncio.run(relay(place))
