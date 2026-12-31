"""Tamper-evident SHA-256 hash-chained provenance ledger for thesis de-AI audits.

Clean-room architecture inspired by rajfirke/provena (Apache-2.0):
1. Pure Python stdlib append-only JSONL ledger where each entry hashes its canonical
   JSON payload chained to `prev_hash` (genesis = 64 zeros).
2. Multi-writer fork prevention: acquires an exclusive file lock (`fcntl.flock` on
   POSIX) and re-reads the current tail hash before every append.
3. Record-before-block semantics: rejected/blocked engineering-guard events (e.g.
   corrupted numbers or protected OMML skips) are persisted to the chain so the
   audit trail proves guardrails fired rather than silently omitting failures.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None  # type: ignore[assignment]

GENESIS_HASH = "0" * 64


def sha256_file(path: str | Path) -> str:
    """Compute streaming SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _canonical_hash(record_without_hash: Dict[str, Any]) -> str:
    raw = json.dumps(
        record_without_hash,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _read_tail_state(ledger_path: Path) -> tuple[int, str]:
    if not ledger_path.exists() or ledger_path.stat().st_size == 0:
        return 0, GENESIS_HASH
    lines = [
        ln.strip()
        for ln in ledger_path.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    if not lines:
        return 0, GENESIS_HASH
    last = json.loads(lines[-1])
    return int(last["seq"]) + 1, str(last["entry_hash"])


def append_event(
    ledger_path: str | Path,
    *,
    stage: str,
    status: str,
    payload: Dict[str, Any],
    input_sha256: Optional[str] = None,
    output_sha256: Optional[str] = None,
) -> Dict[str, Any]:
    """Append a hash-chained event to the JSONL provenance ledger under an exclusive lock."""
    path = Path(ledger_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_suffix(path.suffix + ".lock")

    with open(lock_path, "a+", encoding="utf-8") as lock_f:
        if fcntl is not None:
            fcntl.flock(lock_f.fileno(), fcntl.LOCK_EX)
        try:
            seq, prev_hash = _read_tail_state(path)
            body: Dict[str, Any] = {
                "seq": seq,
                "ts_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "stage": stage,
                "status": status,
                "prev_hash": prev_hash,
                "input_sha256": input_sha256,
                "output_sha256": output_sha256,
                "payload": payload,
            }
            entry_hash = _canonical_hash(body)
            record = {**body, "entry_hash": entry_hash}
            with open(path, "a", encoding="utf-8") as out_f:
                out_f.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            return record
        finally:
            if fcntl is not None:
                fcntl.flock(lock_f.fileno(), fcntl.LOCK_UN)


def verify_chain(ledger_path: str | Path) -> Dict[str, Any]:
    """Verify hash-chain continuity, sequence monotonicity, and record digests."""
    path = Path(ledger_path)
    if not path.exists():
        return {
            "intact": False,
            "total_records": 0,
            "broken_links": [{"seq": None, "reason": "ledger_not_found"}],
        }

    lines = [
        ln.strip()
        for ln in path.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    broken: List[Dict[str, Any]] = []
    expected_prev = GENESIS_HASH

    for expected_seq, raw_line in enumerate(lines):
        try:
            rec = json.loads(raw_line)
        except json.JSONDecodeError as exc:
            broken.append({"seq": expected_seq, "reason": f"invalid_json: {exc}"})
            continue

        if rec.get("seq") != expected_seq:
            broken.append(
                {
                    "seq": expected_seq,
                    "reason": f"seq_mismatch: got {rec.get('seq')}, expected {expected_seq}",
                }
            )

        if rec.get("prev_hash") != expected_prev:
            broken.append(
                {
                    "seq": expected_seq,
                    "reason": "prev_hash_mismatch",
                }
            )

        recorded_hash = rec.get("entry_hash")
        body = {k: v for k, v in rec.items() if k != "entry_hash"}
        recomputed = _canonical_hash(body)
        if recorded_hash != recomputed:
            broken.append(
                {
                    "seq": expected_seq,
                    "reason": "entry_hash_tampered",
                }
            )

        expected_prev = str(recorded_hash or "")

    return {
        "intact": len(broken) == 0 and len(lines) > 0,
        "total_records": len(lines),
        "broken_links": broken,
    }
