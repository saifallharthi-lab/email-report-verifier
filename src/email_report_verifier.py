"""Double-verification for email reports.

Problem: an automated email summary once reported messages that did not
exist in the mailbox. This tool accepts a report claim only when it
matches a source record (sender, subject, date, folder) and rejects
duplicates by message id. It never connects to a mailbox; it verifies
records supplied as JSON, so it is safe to run and test offline.

CS50 link: data structures (dicts/sets), string normalization,
file I/O, and unit testing.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from datetime import datetime
from dataclasses import dataclass


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "")
    return re.sub(r"\s+", " ", text.strip().lower())


def normalize_sender(text: str) -> str:
    text = normalize(text)
    m = re.search(r"<([^>]+)>", text)
    return (m.group(1).strip() if m else text)


_DATE_FORMATS = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d",
                 "%d %b %Y", "%b %d, %Y", "%Y-%m-%dT%H:%M:%S",
                 "%Y-%m-%d %H:%M", "%d-%m-%Y %H:%M")


def normalize_date(text: str) -> str:
    """Return ISO date (YYYY-MM-DD) for common formats, else normalized text."""
    raw = (text or "").strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    # ISO datetime with timezone offset, e.g. 2026-12-25T01:41:00+03:00
    try:
        return datetime.fromisoformat(raw).date().isoformat()
    except ValueError:
        return normalize(raw)


@dataclass(frozen=True)
class Message:
    message_id: str
    sender: str
    subject: str
    date: str
    folder: str

    @classmethod
    def from_dict(cls, data: dict) -> "Message":
        return cls(
            message_id=str(data.get("message_id", "")).strip(),
            sender=str(data.get("sender", "")).strip(),
            subject=str(data.get("subject", "")).strip(),
            date=str(data.get("date", "")).strip(),
            folder=str(data.get("folder", "")).strip(),
        )

    def key(self) -> tuple:
        return (normalize_sender(self.sender), normalize(self.subject),
                normalize_date(self.date), normalize(self.folder))

    def missing_fields(self) -> list[str]:
        return [name for name in ("sender", "subject", "date", "folder")
                if not getattr(self, name).strip()]


def verify(claims: list[dict], source: list[dict],
           seen_ids: set[str] | None = None) -> dict:
    """Return accepted / rejected / duplicate claims with reasons."""
    seen_ids = set(seen_ids or set())
    seen_keys: set[tuple] = set()
    source_by_key = {Message.from_dict(m).key(): Message.from_dict(m)
                     for m in source}
    accepted, rejected, duplicates = [], [], []
    for raw in claims:
        claim = Message.from_dict(raw)
        missing = claim.missing_fields()
        if missing:
            rejected.append({"claim": raw,
                             "reason": "missing fields: " + ", ".join(missing)})
            continue
        if claim.message_id and claim.message_id in seen_ids:
            duplicates.append({"claim": raw, "reason": "duplicate message_id"})
            continue
        match = source_by_key.get(claim.key())
        if match is None:
            rejected.append({"claim": raw,
                             "reason": "not found in source: unverified"})
            continue
        if claim.message_id and match.message_id and \
                claim.message_id != match.message_id:
            rejected.append({"claim": raw,
                             "reason": "message_id mismatch with source"})
            continue
        if not claim.message_id and claim.key() in seen_keys:
            duplicates.append({"claim": raw,
                               "reason": "duplicate claim without message_id"})
            continue
        accepted.append(raw)
        seen_keys.add(claim.key())
        if claim.message_id:
            seen_ids.add(claim.message_id)
    return {"accepted": accepted, "rejected": rejected,
            "duplicates": duplicates,
            "summary": {"accepted": len(accepted),
                        "rejected": len(rejected),
                        "duplicates": len(duplicates)}}


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: email_report_verifier.py CLAIMS.json SOURCE.json")
        return 2
    with open(argv[1], encoding="utf-8") as f:
        claims = json.load(f)
    with open(argv[2], encoding="utf-8") as f:
        source = json.load(f)
    print(json.dumps(verify(claims, source), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
