"""
Sentinel AI: Ingestion Engine Entry Point & Scheduler Loop
Runs background thread polling cybersecurity intelligence feeds every 15 minutes.
"""

import os
import sys
import time
import signal
import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fetcher import fetch_all_feeds
from ai_pipeline import process_threat_article
from db_client import db_client
from alerts import (
    dispatch_discord_threat_alert,
    dispatch_telegram_threat_alert,
    dispatch_pipeline_crash_alert,
    dispatch_daily_discord_digest,
)

# Setup structured logging
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] [%(name)s]: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("sentinel.worker")

POLL_INTERVAL_SECONDS = int(os.getenv("POLL_INTERVAL_SECONDS", "900"))  # Default: 15 minutes
RETENTION_HOURS = int(os.getenv("RETENTION_HOURS", "24"))  # Rolling 24-hour day-by-day retention
DAILY_DIGEST_ENABLED = os.getenv("DAILY_DIGEST_ENABLED", "true").strip().lower() == "true"
DAILY_DIGEST_HOUR = int(os.getenv("DAILY_DIGEST_HOUR", "10"))
DAILY_DIGEST_MINUTE = int(os.getenv("DAILY_DIGEST_MINUTE", "0"))
TIMEZONE_NAME = os.getenv("TZ", "Asia/Kolkata")
RUNNING = True


def signal_handler(sig, frame):
    global RUNNING
    logger.info("Received termination signal. Gracefully shutting down Sentinel AI worker...")
    RUNNING = False


signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)


def run_ingestion_cycle():
    """Executes a single end-to-end ingestion, analysis, storage, and alert cycle."""
    logger.info("Starting Daily Threat Intelligence Ingestion Cycle...")
    start_time = time.time()

    # 1. Automatically purge articles older than 24 hours (day-by-day retention)
    purged_count = db_client.purge_expired_articles(RETENTION_HOURS)
    if purged_count > 0:
        logger.info(f"Daily maintenance: purged {purged_count} stale articles older than {RETENTION_HOURS}h.")

    # 2. Fetch only fresh current day articles
    articles = fetch_all_feeds()
    logger.info(f"Fetched {len(articles)} total articles across feeds.")

    new_articles_count = 0
    alerts_triggered_count = 0

    for article in articles:
        if not RUNNING:
            break

        source_url = article["source_url"]

        # 1. Deduplication Check
        if db_client.check_url_exists(source_url):
            logger.debug(f"Skipping already ingested URL: {source_url}")
            continue

        logger.info(f"New threat identified: '{article['title']}' ({article['source']})")

        # 2. AI Extraction & Vector Embedding Generation
        try:
            analysis = process_threat_article(article["title"], article.get("raw_text", ""))
        except Exception as e:
            logger.error(f"Error processing article '{article['title']}': {e}")
            continue

        # Merge raw metadata with AI extraction results
        record = {
            "source_url": source_url,
            "title": article["title"],
            "summary": analysis["summary"],
            "content": article.get("raw_text", analysis["summary"]),
            "threat_actor": analysis["threat_actor"],
            "severity": analysis["severity"],
            "cve_list": analysis["cve_list"],
            "embedding": analysis["embedding"],
            "source": article["source"],
            "published_at": article.get("published_at", datetime.now(timezone.utc))
        }

        # 3. PostgreSQL Persistence
        inserted = db_client.insert_threat_article(record)
        if inserted:
            new_articles_count += 1

    # 4. Critical Severity Alert Routing (Dispatches pending critical alerts to Discord/Telegram)
    alert_threshold = int(os.getenv("SEVERITY_ALERT_THRESHOLD", "8"))
    pending_alerts = db_client.get_pending_alerts(alert_threshold)
    if pending_alerts:
        logger.info(f"Dispatching {len(pending_alerts)} pending critical threat alerts (Severity >= {alert_threshold})...")
        for alert_item in pending_alerts:
            d_alert = dispatch_discord_threat_alert(alert_item)
            t_alert = dispatch_telegram_threat_alert(alert_item)
            if d_alert or t_alert:
                db_client.mark_alert_sent(alert_item["id"])
                alerts_triggered_count += 1

    elapsed = round(time.time() - start_time, 2)
    logger.info(
        f"Cycle Complete. Ingested {new_articles_count} new threats, "
        f"triggered {alerts_triggered_count} alerts in {elapsed}s."
    )


def maybe_send_daily_digest():
    """Sends the scheduled daily Discord digest once per day at DAILY_DIGEST_HOUR:DAILY_DIGEST_MINUTE."""
    if not DAILY_DIGEST_ENABLED:
        return

    try:
        tz = ZoneInfo(TIMEZONE_NAME)
    except Exception:
        tz = timezone.utc

    now_local = datetime.now(tz)
    scheduled_today = now_local.replace(
        hour=DAILY_DIGEST_HOUR,
        minute=DAILY_DIGEST_MINUTE,
        second=0,
        microsecond=0,
    )

    if now_local < scheduled_today:
        return

    today_date = now_local.date()
    if db_client.has_sent_daily_digest(today_date):
        return

    digest_data = db_client.get_daily_digest_data(hours=RETENTION_HOURS, limit=8)
    sent = dispatch_daily_discord_digest(digest_data, today_date.strftime("%b %d, %Y"))
    if sent:
        db_client.record_daily_digest(today_date, digest_data.get("total_count", 0))


def main():
    logger.info("=" * 65)
    logger.info("SENTINEL AI: Threat Intelligence Autonomous Worker")
    logger.info(f"Polling Interval: {POLL_INTERVAL_SECONDS} seconds ({POLL_INTERVAL_SECONDS // 60} mins)")
    logger.info("=" * 65)

    # Verify initial database readiness
    try:
        db_client.get_connection()
    except Exception as e:
        logger.critical(f"Database readiness check failed: {e}")
        dispatch_pipeline_crash_alert(str(e))
        sys.exit(1)

    while RUNNING:
        try:
            run_ingestion_cycle()
            maybe_send_daily_digest()
        except Exception as e:
            logger.exception(f"Unhandled error during ingestion cycle: {e}")
            dispatch_pipeline_crash_alert(str(e))

        # Sleep with 1-second check intervals and check daily digest schedule every 60s
        logger.info(f"Sleeping for {POLL_INTERVAL_SECONDS} seconds until next cycle...")
        for sec in range(POLL_INTERVAL_SECONDS):
            if not RUNNING:
                break
            if sec > 0 and sec % 60 == 0:
                maybe_send_daily_digest()
            time.sleep(1)

    logger.info("Sentinel AI worker has stopped.")


if __name__ == "__main__":
    main()

