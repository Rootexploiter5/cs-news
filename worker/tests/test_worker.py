"""
Unit tests for Sentinel AI worker modules (no live DB or network calls required).
"""

import os
import sys
import math
from datetime import datetime, timedelta, timezone

# Ensure worker modules are importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from ai_pipeline import (  # noqa: E402
    extract_cves_regex,
    generate_deterministic_embedding,
    heuristic_analysis,
    process_threat_article,
)
from alerts import (  # noqa: E402
    dispatch_daily_discord_digest,
    dispatch_discord_threat_alert,
    get_severity_color,
)
from fetcher import clean_html, parse_published_date  # noqa: E402


def test_extract_cves_regex_deduplicates_and_uppercases():
    text = "Exploit targets cve-2026-12345 and CVE-2026-12345 plus CVE-2025-9999."
    assert extract_cves_regex(text) == ["CVE-2025-9999", "CVE-2026-12345"]


def test_deterministic_embedding_dimension_and_unit_norm():
    vec = generate_deterministic_embedding("LockBit ransomware zero-day test", dim=768)
    assert len(vec) == 768
    norm = math.sqrt(sum(x * x for x in vec))
    assert abs(norm - 1.0) < 1e-3


def test_heuristic_analysis_scores_critical_zero_day():
    res = heuristic_analysis(
        "Emergency patch issued for actively exploited zero-day",
        "LockBit operators abused CVE-2026-55555 in enterprise gateways.",
    )
    assert res.severity == 10
    assert res.threat_actor == "LockBit"
    assert "CVE-2026-55555" in res.cve_list


def test_clean_html_strips_scripts_tags_and_entities():
    raw = "<script>alert(1)</script><p>Critical &amp; urgent <b>patch</b> advisory.</p>"
    assert clean_html(raw) == "Critical & urgent patch advisory."


def test_parse_published_date_returns_utc_aware_datetime():
    class FakeEntry:
        published_parsed = (2026, 11, 26, 6, 30, 0, 3, 330, 0)

    dt = parse_published_date(FakeEntry())
    assert dt.tzinfo == timezone.utc
    assert dt == datetime(2026, 11, 26, 6, 30, 0, tzinfo=timezone.utc)
    cutoff = datetime(2026, 11, 26, 12, 0, 0, tzinfo=timezone.utc) - timedelta(hours=24)
    assert dt >= cutoff


def test_severity_color_and_alert_threshold_gate(monkeypatch):
    assert get_severity_color(10) == 0xFF0033
    assert get_severity_color(7) == 0xFF7700
    assert get_severity_color(5) == 0xFFAA00
    assert get_severity_color(2) == 0x00AAFF

    monkeypatch.setenv("SEVERITY_ALERT_THRESHOLD", "8")
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "")
    # Below threshold returns False without making HTTP calls
    assert dispatch_discord_threat_alert({"severity": 5, "title": "Low issue"}) is False
    # Missing webhook returns False cleanly
    assert dispatch_discord_threat_alert({"severity": 9, "title": "Zero-day"}) is False
    assert dispatch_daily_discord_digest({"total_count": 0, "critical_count": 0, "articles": []}, "Nov 26, 2026") is False


def test_process_threat_article_skips_embedding_when_disabled(monkeypatch):
    monkeypatch.setattr("ai_pipeline.genai_client", None)
    res = process_threat_article(
        "Ransomware hits edge firewall",
        "Threat tracked as CVE-2026-4444.",
        include_embedding=False,
    )
    assert res["embedding"] == []
    assert res["severity"] == 9
    assert "CVE-2026-4444" in res["cve_list"]
