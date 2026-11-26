"""
Sentinel AI: Real-Time Threat Alerts
Dispatches rich Discord embed and Telegram HTML notifications for high-severity threats (Severity >= 8).
"""

import os
import logging
from typing import Dict, Any, List
import requests

logger = logging.getLogger("sentinel.alerts")

DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
SEVERITY_ALERT_THRESHOLD = int(os.getenv("SEVERITY_ALERT_THRESHOLD", "8"))


def get_severity_color(severity: int) -> int:
    """Returns hexadecimal color integer for Discord embed based on severity score."""
    if severity >= 9:
        return 0xFF0033  # Critical Crimson / Red
    if severity >= 7:
        return 0xFF7700  # High Orange
    if severity >= 4:
        return 0xFFAA00  # Medium Amber
    return 0x00AAFF      # Informational Blue


def _get_threshold() -> int:
    return int(os.getenv("SEVERITY_ALERT_THRESHOLD", str(SEVERITY_ALERT_THRESHOLD)))


def dispatch_discord_threat_alert(article: Dict[str, Any]) -> bool:
    """
    Evaluates threat severity. If severity >= SEVERITY_ALERT_THRESHOLD,
    formats a rich Discord embed and sends an HTTP POST request to the webhook.
    """
    threshold = _get_threshold()
    webhook_url = os.getenv("DISCORD_WEBHOOK_URL", DISCORD_WEBHOOK_URL).strip()

    severity = article.get("severity", 1)
    if severity < threshold:
        return False

    if not webhook_url:
        logger.warning(f"[Alert Skipped] Severity {severity} >= {threshold}, but DISCORD_WEBHOOK_URL is not set.")
        return False

    title = article.get("title", "Critical Threat Advisory")
    source_url = article.get("source_url", "")
    summary = article.get("summary", "No summary provided.")
    actor = article.get("threat_actor", "Unknown")
    cves: List[str] = article.get("cve_list", [])
    source = article.get("source", "Sentinel AI Feed")

    cve_display = ", ".join(f"`{c}`" for c in cves) if cves else "*None Identified*"

    embed = {
        "title": f"🚨 [SEV {severity}/10] {title[:200]}",
        "url": source_url,
        "description": summary[:1800],
        "color": get_severity_color(severity),
        "fields": [
            {"name": "Threat Actor", "value": f"`{actor}`", "inline": True},
            {"name": "Severity Rating", "value": f"**{severity} / 10**", "inline": True},
            {"name": "Associated CVEs", "value": cve_display, "inline": False},
            {"name": "Intelligence Source", "value": source, "inline": True},
        ],
        "footer": {"text": "Sentinel AI Autonomous Threat Intelligence Engine"},
    }

    payload = {
        "username": "Sentinel AI Bot",
        "embeds": [embed],
    }

    try:
        response = requests.post(webhook_url, json=payload, timeout=10)
        if response.status_code in [200, 204]:
            logger.info(f"Successfully posted high-severity alert ({severity}/10) to Discord: {title[:50]}")
            return True
        logger.warning(f"Discord webhook responded with HTTP {response.status_code}: {response.text}")
        return False
    except Exception as e:
        logger.error(f"Failed to deliver Discord threat alert: {e}")
        return False


def dispatch_telegram_threat_alert(article: Dict[str, Any]) -> bool:
    """
    Formats an HTML threat bulletin and sends via Telegram Bot API
    if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are configured.
    """
    threshold = _get_threshold()
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", TELEGRAM_BOT_TOKEN).strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", TELEGRAM_CHAT_ID).strip()

    severity = article.get("severity", 1)
    if severity < threshold:
        return False

    if not bot_token or not chat_id:
        return False

    title = article.get("title", "Critical Threat Advisory")
    source_url = article.get("source_url", "")
    summary = article.get("summary", "No summary provided.")
    actor = article.get("threat_actor", "Unknown")
    cves: List[str] = article.get("cve_list", [])
    source = article.get("source", "Sentinel AI Feed")

    cve_str = ", ".join(cves) if cves else "None"

    text = (
        f"🚨 <b>[SEV {severity}/10] THREAT ALERT</b>\n\n"
        f"<b>Title:</b> <a href=\"{source_url}\">{title}</a>\n"
        f"<b>Actor:</b> <code>{actor}</code>\n"
        f"<b>CVEs:</b> <code>{cve_str}</code>\n"
        f"<b>Source:</b> {source}\n\n"
        f"<b>Executive Summary:</b>\n{summary}\n"
    )

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }

    try:
        res = requests.post(url, json=payload, timeout=10)
        if res.status_code == 200:
            logger.info(f"Successfully posted alert to Telegram: {title[:50]}")
            return True
        logger.warning(f"Telegram API responded with {res.status_code}: {res.text}")
        return False
    except Exception as e:
        logger.error(f"Failed to deliver Telegram alert: {e}")
        return False


def dispatch_pipeline_crash_alert(error_details: str):
    """Sends immediate diagnostic notification to Discord if worker encounters fatal loop error."""
    webhook_url = os.getenv("DISCORD_WEBHOOK_URL", DISCORD_WEBHOOK_URL).strip()
    if not webhook_url:
        return

    payload = {
        "username": "Sentinel AI Monitor",
        "embeds": [{
            "title": "⚠️ Sentinel AI Worker Failure",
            "description": f"The threat ingestion pipeline encountered an unhandled exception:\n```{error_details[:1500]}```",
            "color": 0xFF2222,
        }],
    }

    try:
        requests.post(webhook_url, json=payload, timeout=5)
    except Exception:
        pass


def dispatch_daily_discord_digest(digest_data: Dict[str, Any], date_label: str) -> bool:
    """
    Sends a scheduled daily cybersecurity briefing embed to Discord.
    """
    webhook_url = os.getenv("DISCORD_WEBHOOK_URL", DISCORD_WEBHOOK_URL).strip()
    if not webhook_url:
        logger.warning("[Daily Digest Skipped] DISCORD_WEBHOOK_URL is not set.")
        return False

    total_count = digest_data.get("total_count", 0)
    critical_count = digest_data.get("critical_count", 0)
    articles: List[Dict[str, Any]] = digest_data.get("articles", [])

    if articles:
        lines = []
        for idx, art in enumerate(articles[:8], start=1):
            sev = art.get("severity", 1)
            badge = "🔴" if sev >= 8 else ("🟠" if sev >= 6 else "🔵")
            title = art.get("title", "Untitled")[:90]
            url = art.get("source_url", "")
            source = art.get("source", "Feed")
            lines.append(f"{idx}. {badge} **[SEV {sev}/10]** [{title}]({url}) *({source})*")
        highlights = "\n".join(lines)[:3800]
    else:
        highlights = "No new threat intelligence articles were reported in the last 24 hours."

    embed = {
        "title": f"☀️ Sentinel AI Daily Threat Briefing — {date_label}",
        "description": highlights,
        "color": 0xFF0033 if critical_count > 0 else 0x00AAFF,
        "fields": [
            {"name": "24h Reports", "value": f"**{total_count}**", "inline": True},
            {"name": "Critical (Sev >= 8)", "value": f"**{critical_count}**", "inline": True},
        ],
        "footer": {"text": "Sentinel AI Scheduled 10:00 AM Daily Digest"},
    }

    payload = {
        "username": "Sentinel AI Daily Brief",
        "embeds": [embed],
    }

    try:
        res = requests.post(webhook_url, json=payload, timeout=10)
        if res.status_code in [200, 204]:
            logger.info(f"Successfully sent daily 10 AM Discord digest for {date_label} ({total_count} reports).")
            return True
        logger.warning(f"Daily Discord digest failed with HTTP {res.status_code}: {res.text}")
        return False
    except Exception as e:
        logger.error(f"Failed to deliver daily Discord digest: {e}")
        return False
