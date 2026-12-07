"""Runs `onepledge-eval replay --until-step SXX` inside the stack's Compose network (SPEC_DECISIONS 59).

The layer 1 harness always calls each bank at http://127.0.0.1:<ONEPLEDGE_PORT_BASE + offset>
(evaluation runtime/stack_config.py, LOOPBACK and url_of). Inside a container nothing listens on
its own loopback, so this script listens there on each bank's harness port, forwards every
connection to the bank's Compose service, runs the harness as a child process and exits with its
code. The harness itself is used unchanged.

Run by the `replay` tools service of infra/compose.services.yaml from a directory that holds a copy
of the root .env, with the data set mounted at /work/var/data. Usage: loopback_replay.py SXX
"""

from __future__ import annotations

import asyncio
import os
import re
import sys
from collections.abc import Awaitable, Callable
from pathlib import Path

# Bank code, its offset from ONEPLEDGE_PORT_BASE (evaluation runtime/topology.py) and the address
# of its Compose service, which listens on PORT from infra/compose.services.yaml.
BANKS = (
    ("HARBOR", 101, "bank-harbor", 8101),
    ("NORTHGATE", 102, "bank-northgate", 8102),
    ("CALDER", 103, "bank-calder", 8103),
)
STEP = re.compile(r"S[0-9]{2}")
CHUNK = 65536


def port_base(env_file: Path) -> int:
    """ONEPLEDGE_PORT_BASE of the .env in the working directory, as the harness reads it."""
    for line in env_file.read_text(encoding="utf-8").splitlines():
        name, _, value = line.partition("=")
        if name.strip() == "ONEPLEDGE_PORT_BASE":
            return int(value.strip().strip("'\""))
    raise SystemExit("loopback_replay: .env has no ONEPLEDGE_PORT_BASE line")


async def pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """Copy bytes until the reader ends, then close the writer."""
    try:
        while data := await reader.read(CHUNK):
            writer.write(data)
            await writer.drain()
    except (ConnectionError, asyncio.IncompleteReadError):
        pass
    finally:
        writer.close()


Handler = Callable[[asyncio.StreamReader, asyncio.StreamWriter], Awaitable[None]]


def forwarder(host: str, port: int) -> Handler:
    """A connection handler that joins the client to host:port in both directions."""

    async def handle(client_reader: asyncio.StreamReader, client_writer: asyncio.StreamWriter) -> None:
        try:
            bank_reader, bank_writer = await asyncio.open_connection(host, port)
        except OSError:
            client_writer.close()
            return
        await asyncio.gather(pipe(client_reader, bank_writer), pipe(bank_reader, client_writer))

    return handle


async def main(step: str) -> int:
    base = port_base(Path.cwd() / ".env")
    servers = []
    for bank_code, offset, host, port in BANKS:
        listen = base + offset
        servers.append(await asyncio.start_server(forwarder(host, port), "127.0.0.1", listen))
        sys.stdout.write(f"replay-to: 127.0.0.1:{listen} forwards to {host}:{port} ({bank_code})\n")
        sys.stdout.flush()
    data_dir = f"/work/var/data/{os.environ['PROFILE']}-{os.environ['SEED']}"
    child = await asyncio.create_subprocess_exec(
        "onepledge-eval", "replay", "--data-dir", data_dir, "--until-step", step
    )
    exit_code = await child.wait()
    for server in servers:
        server.close()
    return exit_code


if __name__ == "__main__":
    if len(sys.argv) != len(["script", "SXX"]) or not STEP.fullmatch(sys.argv[1]):
        sys.stderr.write("usage: loopback_replay.py SXX (a step id such as S07)\n")
        sys.exit(2)
    sys.exit(asyncio.run(main(sys.argv[1])))
