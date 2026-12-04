"""Cooperative operator maintenance latch; not a same-user security boundary."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re


def maintenance_path() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / "Verona" / "maintenance.json"


def ensure_available() -> None:
    try:
        maintenance_path().stat()
    except FileNotFoundError:
        return
    owner = os.environ.get("VERONA_RECOMMISSION_ID")
    if owner and json.loads(maintenance_path().read_bytes()).get("owner") == owner:
        return
    raise RuntimeError("Verona is offline for operator maintenance. No head or speech was started. "
                       "Wait for the operator to reopen it; do not remove the maintenance latch.")


def retired_path(name: str) -> Path:
    from .agent import session_path
    session_path(name)
    return maintenance_path().parent / "retired-heads" / f"{name.casefold()}.json"


def ensure_head_allowed(name: str) -> None:
    try:
        retired_path(name).stat()
    except FileNotFoundError:
        return
    raise RuntimeError(f"Head {name} was removed by the operator. Do not reopen, recreate or choose a fallback automatically.")


def retired_names() -> set[str]:
    directory = maintenance_path().parent / "retired-heads"
    records = list(directory.glob("*.json"))
    if len(records) > 256:
        raise RuntimeError("Retired-head inventory exceeds its explicit bound; operator review required.")
    return {path.stem.casefold() for path in records}


def begin(owner: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{32}", owner):
        raise ValueError("Supply the maintenance session UUID without hyphens.")
    path = maintenance_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump({"owner": owner, "started": datetime.now(timezone.utc).isoformat()}, stream)


def end(owner: str) -> None:
    path = maintenance_path()
    raw = path.read_bytes()
    value = json.loads(raw)
    if value.get("owner") != owner:
        raise RuntimeError("Maintenance belongs to another operation; latch retained.")
    if path.read_bytes() != raw:
        raise RuntimeError("Maintenance ownership changed; latch retained.")
    path.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("begin", "end", "retire-head", "restore-head"))
    parser.add_argument("--owner", required=True)
    parser.add_argument("--head")
    args = parser.parse_args()
    if args.action in ("retire-head", "restore-head"):
        if json.loads(maintenance_path().read_bytes()).get("owner") != args.owner:
            raise RuntimeError("Only the current maintenance operation can retire or restore a head name.")
        if not args.head:
            parser.error("--head is required.")
        path = retired_path(args.head)
        if args.action == "retire-head":
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x", encoding="utf-8") as stream:
                json.dump({"session": args.head, "removed": datetime.now(timezone.utc).isoformat()}, stream)
            print("Head name retired; no existing process was closed by this bookkeeping action.")
        else:
            path.unlink()
            print("Head name explicitly restored; no head was created.")
        return
    (begin if args.action == "begin" else end)(args.owner)
    print("Verona maintenance " + ("enabled." if args.action == "begin" else "released."))


if __name__ == "__main__":
    main()
