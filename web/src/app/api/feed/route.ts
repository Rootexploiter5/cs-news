import { NextRequest, NextResponse } from "next/server";
import { query } from "@/lib/db";
import { ThreatArticle, ThreatStats } from "@/types/threat";
import { requireApiAccess, checkRateLimit } from "@/lib/security";
import { reportServerError } from "@/lib/errorTracker";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const authDenied = requireApiAccess(request);
  if (authDenied) return authDenied;

  const rateDenied = checkRateLimit(request, "feed", 60, 60_000);
  if (rateDenied) return rateDenied;

  const searchParams = request.nextUrl.searchParams;
  const search = (searchParams.get("search") || "").slice(0, 200);
  const parsedSeverity = parseInt(searchParams.get("severity_min") || "0", 10);
  const severityMin = Number.isNaN(parsedSeverity) ? 0 : Math.min(Math.max(parsedSeverity, 0), 10);
  const source = (searchParams.get("source") || "").slice(0, 100);

  try {
    const whereClauses: string[] = ["1=1"];
    const params: any[] = [];
    let paramIndex = 1;

    if (search) {
      whereClauses.push(
        `(title ILIKE $${paramIndex} OR summary ILIKE $${paramIndex} OR threat_actor ILIKE $${paramIndex} OR cve_list::text ILIKE $${paramIndex})`
      );
      params.push(`%${search}%`);
      paramIndex++;
    }

    if (severityMin > 0) {
      whereClauses.push(`severity >= $${paramIndex}`);
      params.push(severityMin);
      paramIndex++;
    }

    if (source && source !== "all") {
      whereClauses.push(`source ILIKE $${paramIndex}`);
      params.push(`%${source}%`);
      paramIndex++;
    }

    const whereSql = whereClauses.join(" AND ");

    const articlesSql = `
      SELECT id, source_url, title, summary, content, threat_actor, severity, cve_list, source, published_at, created_at
      FROM threat_articles
      WHERE ${whereSql}
      ORDER BY published_at DESC
      LIMIT 100;
    `;
    const articlesRes = await query<ThreatArticle>(articlesSql, params);

    const statsSql = `
      SELECT 
        COUNT(*)::int as total,
        COUNT(CASE WHEN severity >= 8 THEN 1 END)::int as critical,
        COUNT(DISTINCT threat_actor)::int as actors
      FROM threat_articles;
    `;
    const statsRes = await query(statsSql);
    const row = statsRes.rows[0] || {};

    const cveSql = `
      SELECT DISTINCT jsonb_array_elements_text(cve_list) as cve
      FROM threat_articles
      WHERE cve_list IS NOT NULL AND jsonb_array_length(cve_list) > 0;
    `;
    const cveRes = await query(cveSql);

    const stats: ThreatStats = {
      totalThreats: row.total || 0,
      criticalCount: row.critical || 0,
      threatActorsCount: row.actors || 0,
      activeCves: cveRes.rowCount || 0,
    };

    return NextResponse.json({
      success: true,
      articles: articlesRes.rows,
      stats,
    });
  } catch (error: unknown) {
    await reportServerError("GET /api/feed", error);

    return NextResponse.json(
      {
        success: false,
        error: "Failed to query live threat feed from database.",
        articles: [],
        stats: {
          totalThreats: 0,
          criticalCount: 0,
          activeCves: 0,
          threatActorsCount: 0,
        },
      },
      { status: 500 }
    );
  }
}
