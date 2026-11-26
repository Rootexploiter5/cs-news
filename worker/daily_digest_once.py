"""
Sentinel AI: One-Shot Daily Discord Digest Runner (for GitHub Actions / Cloud Cron)
Fetches last 24h RSS feeds, scores threats via Gemini/heuristic, and posts the daily Discord briefing
without requiring PostgreSQL or Docker.
"""

import os
import sys
import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fetcher import fetch_all_feeds
from ai_pipeline import process_threat_article
from alerts import dispatch_daily_discord_digest

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] [%(name)s]: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("sentinel.daily_digest_once")


def main() -> int:
    webhook_url = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
    if not webhook_url:
        logger.error("DISCORD_WEBHOOK_URL secret/env is not set. Aborting daily digest.")
        return 1

    tz_name = os.getenv("TZ", "Asia/Kolkata")
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = timezone.utc

    date_label = datetime.now(tz).strftime("%b %d, %Y")
    logger.info(f"Running one-shot daily threat digest for {date_label} ({tz_name})...")

    raw_articles = fetch_all_feeds()
    logger.info(f"Fetched {len(raw_articles)} articles within last 24 hours.")

    analyzed = []
    for art in raw_articles:
        try:
            result = process_threat_article(
                art["title"],
                art.get("raw_text", ""),
                include_embedding=False,
            )
            analyzed.append({
                "title": art["title"],
                "source_url": art["source_url"],
                "severity": result["severity"],
                "threat_actor": result["threat_actor"],
                "source": art["source"],
                "cve_list": result["cve_list"],
                "published_at": art.get("published_at", datetime.now(timezone.utc)),
            })
        except Exception as e:
            logger.warning(f"Failed analyzing article '{art.get('title', '')}': {e}")

    analyzed.sort(key=lambda x: (x["severity"], x["published_at"]), reverse=True)
    critical_count = sum(1 for a in analyzed if a["severity"] >= 8)

    digest_data = {
        "total_count": len(analyzed),
        "critical_count": critical_count,
        "articles": analyzed[:8],
    }

    ok = dispatch_daily_discord_digest(digest_data, date_label)
    if not ok:
        logger.error("Failed to deliver daily Discord digest.")
        return 1

    logger.info(f"Daily Discord digest delivered successfully ({len(analyzed)} total, {critical_count} critical).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
