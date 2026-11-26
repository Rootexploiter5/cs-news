import { Pool, QueryResult, QueryResultRow } from "pg";

let pool: Pool | null = null;

function getConnectionString(): string {
  const connStr = process.env.DATABASE_URL || process.env.HOST_DATABASE_URL;
  if (!connStr) {
    throw new Error("DATABASE_URL or HOST_DATABASE_URL environment variable is not configured.");
  }
  return connStr;
}

function getPool(): Pool {
  if (!pool) {
    pool = new Pool({
      connectionString: getConnectionString(),
      max: 10,
      idleTimeoutMillis: 30000,
      connectionTimeoutMillis: 5000,
    });

    pool.on("error", (err) => {
      console.error("Unexpected error on idle PostgreSQL client", err);
    });
  }
  return pool;
}

export async function query<T extends QueryResultRow = any>(
  text: string,
  params?: any[]
): Promise<QueryResult<T>> {
  const start = Date.now();
  try {
    const res = await getPool().query<T>(text, params);
    const duration = Date.now() - start;
    if (process.env.NODE_ENV === "development") {
      console.log("Executed query", { text: text.substring(0, 60), duration, rows: res.rowCount });
    }
    return res;
  } catch (error) {
    console.error("Database query execution error:", { text: text.substring(0, 120), error });
    throw error;
  }
}
