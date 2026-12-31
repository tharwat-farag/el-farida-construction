import { NextRequest, NextResponse } from "next/server";
import goldSnapshot from "@/data/gold_snapshot.json";
import { getAvailableCompanies, getCompanyAnalytics } from "@/lib/analytics";
import type { GoldSnapshot } from "@/types/gold";

/**
 * Read-only Analytics Serving API backed exclusively by the Gold snapshot export.
 * Never connects to operational PostgreSQL and never exposes SQLite files or secrets.
 */
export async function GET(req: NextRequest) {
  const snapshot = goldSnapshot as GoldSnapshot;
  const companyCode = req.nextUrl.searchParams.get("company");

  if (!companyCode) {
    const companies = getAvailableCompanies(snapshot);
    return NextResponse.json({
      generated_at: snapshot.generated_at,
      refresh_mode: snapshot.refresh_mode ?? "periodic_snapshot",
      pipeline_meta: snapshot.pipeline_meta ?? null,
      default_company_code: snapshot.default_company_code ?? snapshot.company.code,
      companies,
    });
  }

  const dataset = getCompanyAnalytics(snapshot, companyCode);
  if (!dataset) {
    return NextResponse.json(
      { error: `Company '${companyCode}' not found in Gold analytics snapshot.` },
      { status: 404 }
    );
  }

  return NextResponse.json({
    generated_at: snapshot.generated_at,
    refresh_mode: snapshot.refresh_mode ?? "periodic_snapshot",
    pipeline_meta: snapshot.pipeline_meta ?? null,
    data: dataset,
  });
}
