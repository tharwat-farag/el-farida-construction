import type {
  GoldCompany,
  GoldCompanyDataset,
  GoldProject,
  GoldPurchaseOrder,
  GoldSnapshot,
} from "@/types/gold";

export interface CompanyOption {
  code: string;
  name_en: string;
  project_count: number;
  po_count: number;
}

export function getAvailableCompanies(snapshot: GoldSnapshot): CompanyOption[] {
  if (snapshot.companies && Object.keys(snapshot.companies).length > 0) {
    return Object.values(snapshot.companies)
      .map((ds) => ({
        code: ds.company.code,
        name_en: ds.company.name_en,
        project_count: ds.projects.length,
        po_count: ds.purchase_orders.length,
      }))
      .sort((a, b) => b.project_count - a.project_count || a.code.localeCompare(b.code));
  }
  return [
    {
      code: snapshot.company.code,
      name_en: snapshot.company.name_en,
      project_count: snapshot.projects.length,
      po_count: snapshot.purchase_orders.length,
    },
  ];
}

export function resolveDefaultCompanyCode(snapshot: GoldSnapshot): string {
  if (snapshot.default_company_code && snapshot.companies?.[snapshot.default_company_code]) {
    return snapshot.default_company_code;
  }
  const available = getAvailableCompanies(snapshot);
  return available[0]?.code ?? snapshot.company.code;
}

/**
 * Strictly company-scoped read-only selector.
 * Never merges totals from multiple companies.
 */
export function getCompanyAnalytics(
  snapshot: GoldSnapshot,
  companyCode?: string | null
): (GoldCompanyDataset & { company: GoldCompany }) | null {
  const code = companyCode?.trim();
  if (!code) {
    const fallback = resolveDefaultCompanyCode(snapshot);
    return snapshot.companies?.[fallback] ?? snapshot;
  }
  if (snapshot.companies) {
    return snapshot.companies[code] ?? null;
  }
  return snapshot.company.code === code ? snapshot : null;
}

export function filterProjects(
  projects: GoldProject[],
  opts: {
    activity?: string;
    status?: string;
    search?: string;
  }
): GoldProject[] {
  const act = (opts.activity ?? "all").toLowerCase();
  const st = (opts.status ?? "all").toLowerCase();
  const q = (opts.search ?? "").trim().toLowerCase();
  return projects.filter((p) => {
    if (act !== "all" && p.activity.toLowerCase() !== act) return false;
    if (st !== "all" && p.status.toLowerCase() !== st) return false;
    if (q) {
      const hay = `${p.project_code} ${p.project_name}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

export function filterPurchaseOrders(
  pos: GoldPurchaseOrder[],
  opts: {
    status?: string;
    search?: string;
    fromDate?: string;
    toDate?: string;
  }
): GoldPurchaseOrder[] {
  const st = (opts.status ?? "all").toLowerCase();
  const q = (opts.search ?? "").trim().toLowerCase();
  const from = (opts.fromDate ?? "").trim();
  const to = (opts.toDate ?? "").trim();
  return pos.filter((po) => {
    if (st !== "all" && po.status.toLowerCase() !== st) return false;
    if (from && po.order_date < from) return false;
    if (to && po.order_date > to) return false;
    if (q) {
      const hay = `${po.po_number} ${po.supplier_name} ${po.project_code}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

export function sumAmountsByCurrency(
  rows: Array<{ currency_code: string; amount: number }>
): Record<string, number> {
  const totals: Record<string, number> = {};
  for (const row of rows) {
    const ccy = (row.currency_code || "EGP").toUpperCase();
    totals[ccy] = Math.round(((totals[ccy] ?? 0) + row.amount) * 100) / 100;
  }
  return totals;
}

export function csvEscape(value: string | number | null | undefined): string {
  const str = value === null || value === undefined ? "" : String(value);
  if (str.includes(",") || str.includes('"') || str.includes("\n")) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

export function buildCsv(
  headers: string[],
  rows: Array<Array<string | number | null | undefined>>
): string {
  const head = headers.map(csvEscape).join(",");
  const body = rows.map((r) => r.map(csvEscape).join(",")).join("\n");
  return body ? `${head}\n${body}` : head;
}
