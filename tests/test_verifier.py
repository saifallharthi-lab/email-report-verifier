import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from email_report_verifier import verify  # noqa: E402

SOURCE = [
    {"message_id": "m1", "sender": "no_reply@snapchat.com",
     "subject": "Your Lens is live!", "date": "2026-12-25", "folder": "Inbox"},
    {"message_id": "m2", "sender": "cme@stanford.example",
     "subject": "Certificate attached", "date": "2026-12-25", "folder": "Inbox"},
]


def test_accepts_matching_claim():
    r = verify([SOURCE[0]], SOURCE)
    assert r["summary"] == {"accepted": 1, "rejected": 0, "duplicates": 0}


def test_rejects_invented_message():
    invented = {"message_id": "x", "sender": "info@example.com",
                "subject": "10,000 Credits FREE.", "date": "2026-12-21",
                "folder": "Spam"}
    r = verify([invented], SOURCE)
    assert r["summary"]["rejected"] == 1
    assert "unverified" in r["rejected"][0]["reason"]


def test_rejects_duplicate_by_id():
    r = verify([SOURCE[0], SOURCE[0]], SOURCE)
    assert r["summary"] == {"accepted": 1, "rejected": 0, "duplicates": 1}


def test_rejects_wrong_folder():
    wrong = dict(SOURCE[0], folder="Spam")
    assert verify([wrong], SOURCE)["summary"]["rejected"] == 1


def test_normalizes_case_and_spaces():
    messy = dict(SOURCE[1], sender="  CME@Stanford.Example ",
                 subject="Certificate   attached")
    assert verify([messy], SOURCE)["summary"]["accepted"] == 1


def test_missing_message_id_accepted_by_key():
    claim = {k: v for k, v in SOURCE[0].items() if k != "message_id"}
    assert verify([claim], SOURCE)["summary"]["accepted"] == 1


def test_duplicate_without_message_id():
    claim = {k: v for k, v in SOURCE[0].items() if k != "message_id"}
    r = verify([claim, dict(claim)], SOURCE)
    assert r["summary"] == {"accepted": 1, "rejected": 0, "duplicates": 1}


def test_seen_ids_duplicate():
    r = verify([SOURCE[0]], SOURCE, seen_ids={"m1"})
    assert r["summary"]["duplicates"] == 1


def test_message_id_mismatch_rejected():
    claim = dict(SOURCE[0], message_id="other")
    r = verify([claim], SOURCE)
    assert r["summary"]["rejected"] == 1
    assert "mismatch" in r["rejected"][0]["reason"]


def test_date_format_variants_match():
    for d in ("25-12-2026", "25/12/2026", "2026/12/25", "25 Dec 2026",
              "Dec 25, 2026", "2026-12-25T01:41:00+03:00"):
        claim = dict(SOURCE[0], date=d)
        assert verify([claim], SOURCE)["summary"]["accepted"] == 1, d


def test_wrong_date_rejected():
    claim = dict(SOURCE[0], date="2026-12-24")
    assert verify([claim], SOURCE)["summary"]["rejected"] == 1


def test_sender_display_name_format():
    claim = dict(SOURCE[0], sender="Snapchat <no_reply@snapchat.com>")
    assert verify([claim], SOURCE)["summary"]["accepted"] == 1


def test_empty_fields_rejected():
    for field in ("sender", "subject", "date", "folder"):
        claim = dict(SOURCE[0], **{field: "  "})
        r = verify([claim], SOURCE)
        assert r["summary"]["rejected"] == 1, field
        assert "missing fields" in r["rejected"][0]["reason"]


def test_arabic_unicode_subject():
    src = [{"message_id": "a1", "sender": "alerts@example.com",
            "subject": "تنبيه أمان الحساب", "date": "2026-12-25",
            "folder": "Inbox"}]
    claim = dict(src[0], subject="  تنبيه   أمان الحساب ")
    assert verify([claim], src)["summary"]["accepted"] == 1
    invented = dict(src[0], message_id="a2", subject="رسالة غير موجودة")
    assert verify([invented], src)["summary"]["rejected"] == 1


def test_empty_claims_and_source():
    assert verify([], SOURCE)["summary"] == {
        "accepted": 0, "rejected": 0, "duplicates": 0}
    assert verify([SOURCE[0]], [])["summary"]["rejected"] == 1
