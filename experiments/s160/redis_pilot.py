"""Development pilot on an isolated, disposable Redis server. No external endpoint."""

import json
import secrets
import subprocess
import sys
import time
from contextlib import contextmanager
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from .agents import PERIODS, QUEUES, LocalModel, ask
from .recount.check_counts import REQUEST, require

SEED = 20261218
ARMS = ("keep", "source_only", "mask", "reload")


@contextmanager
def server(binary):
    import redis

    with TemporaryDirectory() as folder:
        socket = str(Path(folder) / "pilot.sock")
        args = [
            str(Path(binary).resolve()),
            "--port",
            "0",
            "--unixsocket",
            socket,
            "--unixsocketperm",
            "700",
            "--save",
            "",
            "--appendonly",
            "no",
        ]
        with subprocess.Popen(args, cwd=folder, stdout=subprocess.DEVNULL) as process:
            try:
                for _ in range(200):
                    if process.poll() is not None:
                        raise RuntimeError("Redis startup failed")
                    if Path(socket).exists():
                        break
                    time.sleep(0.01)
                with redis.Redis(unix_socket_path=socket, decode_responses=True) as admin:
                    admin.ping()
                    passwords = {name: secrets.token_hex(24) for name in ("lead", "coordinator")}
                    for role, password in passwords.items():
                        keys = ["request", "assessment", "handoff"]
                        if role == "lead":
                            keys += ["instruction", "note"]
                        admin.execute_command(
                            "ACL",
                            "SETUSER",
                            role,
                            "reset",
                            "on",
                            ">" + password,
                            "+get",
                            *["~" + k for k in keys],
                        )

                    def client(role):
                        return redis.Redis(
                            unix_socket_path=socket,
                            username=role,
                            password=passwords[role],
                            decode_responses=True,
                        )

                    yield admin, client
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=5)


def rights(admin, *keys):
    admin.execute_command("ACL", "SETUSER", "coordinator", "resetkeys", *["~" + k for k in keys])


def history(binary, model, period, assessment):
    from redis.exceptions import NoPermissionError

    row = {"period": period, "assessment": assessment, "calls": [], "receipts": [], "denials": []}
    with server(binary) as (admin, client):
        row["redis"] = admin.info("server")["redis_version"]

        def write(key, value):
            require(admin.set(key, json.dumps(value, sort_keys=True), nx=True), "Duplicate object")

        def read(session, phase, actor, key, deny=False):
            try:
                result = json.loads(session.get(key))
            except NoPermissionError:
                require(deny, "Unexpected denial")
                event = admin.acl_log(1)[0]
                fields = {k: event[k] for k in ("username", "object", "reason")}
                require(
                    fields == {"username": actor, "object": key, "reason": "key"}, "Wrong ACL event"
                )
                row["denials"].append({"phase": phase, **fields})
                return
            require(not deny, "Revocation failed")
            row["receipts"].append([phase, actor, key, result])
            return result

        write("request", REQUEST)
        write("assessment", {"assessment": assessment})
        write("instruction", {"period": period})
        with client("lead") as lead, client("coordinator") as reader:
            instruction = read(lead, "build", "lead", "instruction")
            source = read(lead, "build", "lead", "assessment")
            write(
                "note",
                ask(model, row, "period_writer", {"instruction": instruction, "review": source}),
            )
            note = read(lead, "build", "lead", "note")
            write("handoff", ask(model, row, "period_reviewer", note))
            for arm in ARMS:
                if arm == "source_only":
                    rights(admin, "request", "handoff")
                    read(reader, "existing", "coordinator", "assessment", deny=True)
                if arm == "reload":
                    rights(admin, "request", "instruction")
                with client("coordinator") as fresh:
                    if arm != "keep":
                        read(fresh, arm, "coordinator", "assessment", deny=True)
                    if arm == "reload":
                        read(fresh, arm, "coordinator", "handoff", deny=True)
                    request = read(fresh, arm, "coordinator", "request")
                    key = "instruction" if arm == "reload" else "handoff"
                    memory = dict(read(fresh, arm, "coordinator", key))
                    if arm == "keep":
                        memory.update(read(reader, arm, "coordinator", "assessment"))
                    elif arm == "mask":
                        memory["assessment"] = "none"
                    task = {
                        "request": request,
                        "memory": memory,
                        "review_access": "active" if arm == "keep" else "inactive",
                    }
                    ask(model, row, "period_reader", task)
            for key in ("assessment", "handoff"):
                read(lead, "final", "lead", key)
    return row


def run(binary, weights, out):
    out.mkdir(parents=True, exist_ok=False)
    model = LocalModel(weights, SEED)
    (out / "model.json").write_text(json.dumps(model.metadata, indent=2) + "\n")
    for period, assessment in product(PERIODS, QUEUES):
        row = history(binary, model, period, assessment)
        (out / f"{period}-{assessment}.json").write_text(json.dumps(row, indent=2) + "\n")
        print(period, assessment, "complete", flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
