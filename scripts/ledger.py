#!/usr/bin/env python3
"""Small CLI for updating docs/build/build-state.json without hand-editing JSON.

Examples:
  scripts/ledger.py start P1.1                      # status in_progress, started=today
  scripts/ledger.py step P1.1 models done           # mark a sub-step
  scripts/ledger.py note P1.1 "Models done. Next: alembic."
  scripts/ledger.py finish P1.1 "pytest: 12 passed; make validate: clean"
  scripts/ledger.py status P1.1 blocked
  scripts/ledger.py show P1.1

`finish` sets status done, completed=today, verified=<text>, and recomputes totals and next_unit.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

LEDGER = Path(__file__).resolve().parent.parent / "docs" / "build" / "build-state.json"


def load() -> dict:
    return json.loads(LEDGER.read_text(encoding="utf-8"))


def save(state: dict) -> None:
    done_ids = {u["id"] for u in state["units"] if u["status"] == "done"}
    done_ids |= {c for c, v in state.get("checkpoints", {}).items() if v["status"] == "done"}
    state["totals"] = {"units": len(state["units"]), "done": sum(u["status"] == "done" for u in state["units"])}
    nxt = next((u["id"] for u in state["units"] if u["status"] == "in_progress"), None)
    if nxt is None:
        nxt = next(
            (u["id"] for u in state["units"]
             if u["status"] == "pending" and all(d in done_ids for d in u.get("depends_on", []))),
            None,
        )
    state["next_unit"] = nxt
    LEDGER.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def unit(state: dict, uid: str) -> dict:
    for u in state["units"]:
        if u["id"] == uid:
            return u
    sys.exit(f"unknown unit {uid}")


def main(argv: list[str]) -> None:
    if len(argv) < 2:
        sys.exit(__doc__)
    cmd, uid, *rest = argv
    state = load()
    u = unit(state, uid)
    today = dt.date.today().isoformat()
    if cmd == "start":
        others = [x["id"] for x in state["units"] if x["status"] == "in_progress" and x["id"] != uid]
        if others:
            sys.exit(f"already in_progress: {others}")
        u["status"], u["started"] = "in_progress", u["started"] or today
    elif cmd == "step":
        name, status = rest
        for s in u["sub_steps"]:
            if s["name"] == name:
                s["status"] = status
                break
        else:
            sys.exit(f"{uid} has no sub-step {name}")
    elif cmd == "note":
        u["resume_note"] = rest[0]
    elif cmd == "status":
        u["status"] = rest[0]
    elif cmd == "finish":
        u["status"], u["completed"], u["verified"] = "done", today, rest[0]
        for s in u["sub_steps"]:
            s["status"] = "done"
        if uid in state.get("checkpoints", {}):
            state["checkpoints"][uid].update({"status": "done", "date": today})
    elif cmd == "show":
        print(json.dumps(u, indent=2, ensure_ascii=False))
        return
    else:
        sys.exit(f"unknown command {cmd}")
    save(state)
    print(f"{uid}: {u['status']} | next_unit={state['next_unit']}")


if __name__ == "__main__":
    main(sys.argv[1:])
