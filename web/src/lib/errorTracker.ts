/**
 * Lightweight server-side error tracker.
 * Logs structured error JSON and dispatches critical operational alerts to Discord
 * with 5-minute per-signature deduplication so outages don't spam webhooks.
 */

const recentAlerts = new Map<string, number>();
const ALERT_COOLDOWN_MS = 5 * 60 * 1000;

export async function reportServerError(
  context: string,
  error: unknown,
  extra?: Record<string, string | number | undefined>
): Promise<void> {
  const message = error instanceof Error ? error.message : String(error);
  const stack = error instanceof Error ? error.stack : undefined;

  const entry = {
    timestamp: new Date().toISOString(),
    level: "ERROR",
    context,
    message,
    ...(extra ? { extra } : {}),
  };

  console.error("[Sentinel ErrorTracker]", JSON.stringify(entry));
  if (stack) {
    console.error(stack);
  }

  const webhookUrl = process.env.DISCORD_WEBHOOK_URL?.trim();
  if (!webhookUrl) return;

  const dedupeKey = `${context}:${message.slice(0, 80)}`;
  const now = Date.now();
  const lastSent = recentAlerts.get(dedupeKey) || 0;
  if (now - lastSent < ALERT_COOLDOWN_MS) return;

  recentAlerts.set(dedupeKey, now);

  try {
    await fetch(webhookUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: "Sentinel AI Error Monitor",
        embeds: [
          {
            title: `⚠️ Web API / UI Error: ${context}`,
            description: `\`\`\`${message.slice(0, 1200)}\`\`\``,
            color: 0xff3333,
            timestamp: entry.timestamp,
          },
        ],
      }),
    });
  } catch (notifyErr) {
    console.warn("Failed to dispatch error notification to Discord:", notifyErr);
  }
}
