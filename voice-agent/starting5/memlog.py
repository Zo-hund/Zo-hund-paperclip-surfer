"""AMX OS Memory - minimal append-only, versioned decision and handoff log.

Local SIM RUN only. Synthetic data. No network, no live systems.
Each line of the log is one entry; entries are never edited or deleted.
A correction is a new entry that supersedes an older one.
Every entry carries rev (1, 2, 3...) and a SHA-256 hash chained to the previous entry.
"""
import fcntl
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone

LOG = os.environ.get("AMX_MEMLOG", os.path.join(os.path.dirname(__file__), "data", "memlog.jsonl"))
ROLES_FILE = os.environ.get("AMX_ROLES", os.path.join(os.path.dirname(__file__), "roles.json"))

STATUSES = {"proposed", "verified", "approved", "superseded"}
FIELDS = ("scope", "source", "owner", "status", "next_action", "decision")
# Things the log must never hold.
BLOCKED = re.compile(r"(password|passwd|api[_ -]?key|secret|token|ssn|\b\d{3}-\d{2}-\d{4}\b|@[a-z0-9-]+\.[a-z]{2,})", re.I)


class Denied(Exception):
    pass


def roles():
    with open(ROLES_FILE) as f:
        return json.load(f)


def can_read(role, scope):
    r = roles()[role]
    if scope == "public_lobby":
        return True
    if scope == "private_team":
        return r["kind"] in ("operator", "agent")
    if scope.startswith("session:"):
        return r["kind"] == "operator" or r.get("session") == scope
    return False


def can_write(role, scope):
    r = roles()[role]
    if r["kind"] == "operator":
        return True
    if r["kind"] == "agent":
        return scope == "private_team"
    return r["kind"] == "trainee" and r.get("session") == scope


def _entries():
    if not os.path.exists(LOG):
        return []
    with open(LOG) as f:
        return [json.loads(line) for line in f if line.strip()]


def _hash(body):
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def _append(role, fields):
    scope = fields["scope"]
    if not can_write(role, scope):
        raise Denied(f"{role} may not write to {scope}")
    if roles()[role]["kind"] == "agent" and fields["status"] != "proposed":
        raise Denied("agents may only propose")
    if fields["status"] not in STATUSES:
        raise ValueError("bad status")
    for k in FIELDS:
        if not fields.get(k):
            raise ValueError(f"missing field {k}")
    for v in fields.values():
        if isinstance(v, str) and BLOCKED.search(v):
            raise ValueError("blocked content (secret or personal data) refused")
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)  # one writer at a time keeps rev and hash chain intact
        return _write_locked(role, fields)


def _write_locked(role, fields):
    prior = _entries()
    body = dict(fields)
    body["rev"] = len(prior) + 1
    body["id"] = f"E{body['rev']:04d}"
    body["written_by"] = role
    body["timestamp"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    body["prev_hash"] = prior[-1]["hash"] if prior else "GENESIS"
    body["hash"] = _hash(body)
    with open(LOG, "a") as f:
        f.write(json.dumps(body, sort_keys=True) + "\n")
    return body


def record(role, **fields):
    fields.setdefault("supersedes", None)
    return _append(role, fields)


def correct(role, entry_id, **changes):
    old = next((e for e in _entries() if e["id"] == entry_id), None)
    if old is None:
        raise KeyError(entry_id)
    if not can_read(role, old["scope"]):
        raise Denied("cannot correct what you cannot read")
    new = {k: old[k] for k in FIELDS}
    new.update(changes)
    new["supersedes"] = entry_id
    return _append(role, new)


def visible(role):
    return [e for e in _entries() if can_read(role, e["scope"])]


def current(role):
    """Latest view: entries not superseded by a later entry."""
    vis = visible(role)
    replaced = {e["supersedes"] for e in _entries() if e.get("supersedes")}
    return [e for e in vis if e["id"] not in replaced]


def history(role, entry_id):
    by_id = {e["id"]: e for e in visible(role)}
    chain, cur = [], by_id.get(entry_id)
    while cur:
        chain.append(cur)
        cur = by_id.get(cur.get("supersedes"))
    return list(reversed(chain))


def export(role, scope):
    if not can_read(role, scope):
        raise Denied(f"{role} may not export {scope}")
    return {
        "scope": scope,
        "exported_by": role,
        "log_rev": len(_entries()),
        "entries": [e for e in visible(role) if e["scope"] == scope],
    }


def verify_chain():
    prev = "GENESIS"
    for i, e in enumerate(_entries(), 1):
        body = {k: v for k, v in e.items() if k != "hash"}
        if e["rev"] != i or e["prev_hash"] != prev or _hash(body) != e["hash"]:
            return False, i
        prev = e["hash"]
    return True, len(_entries())


if __name__ == "__main__":
    print(json.dumps(verify_chain()))
