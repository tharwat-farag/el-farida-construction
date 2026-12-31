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

export interface StatusCountItem {
  status: string;
  count: number;
  amount: number;
}

export function countProjectsByStatus(projects: GoldProject[]): StatusCountItem[] {
  const map = new Map<string, StatusCountItem>();
  for (const p of projects) {
    const key = (p.status || "unknown").toLowerCase();
    const cur = map.get(key) ?? { status: key, count: 0, amount: 0 };
    cur.count += 1;
    cur.amount = Math.round((cur.amount + p.contract_value) * 100) / 100;
    map.set(key, cur);
  }
  return Array.from(map.values()).sort((a, b) => b.count - a.count || a.status.localeCompare(b.status));
}

export function countPurchaseOrdersByStatus(
  pos: GoldPurchaseOrder[]
): StatusCountItem[] {
  const map = new Map<string, StatusCountItem>();
  for (const po of pos) {
    const key = (po.status || "unknown").toLowerCase();
    const cur = map.get(key) ?? { status: key, count: 0, amount: 0 };
    cur.count += 1;
    cur.amount = Math.round((cur.amount + po.total_amount) * 100) / 100;
    map.set(key, cur);
  }
  return Array.from(map.values()).sort((a, b) => b.count - a.count || a.status.localeCompare(b.status));
}

export function getProcurementSplit(pos: GoldPurchaseOrder[]): {
  activeCount: number;
  cancelledCount: number;
  activeByCurrency: Record<string, number>;
  cancelledByCurrency: Record<string, number>;
  receivedQtyTotal: number;
  orderedQtyTotal: number;
} {
  const activeRows: Array<{ currency_code: string; amount: number }> = [];
  const cancelledRows: Array<{ currency_code: string; amount: number }> = [];
  let activeCount = 0;
  let cancelledCount = 0;
  let receivedQtyTotal = 0;
  let orderedQtyTotal = 0;

  for (const po of pos) {
    const isCancelled = (po.status || "").toLowerCase() === "cancelled";
    if (isCancelled) {
      cancelledCount += 1;
      cancelledRows.push({ currency_code: po.currency_code, amount: po.total_amount });
    } else {
      activeCount += 1;
      activeRows.push({ currency_code: po.currency_code, amount: po.total_amount });
      receivedQtyTotal += po.received_qty;
      orderedQtyTotal += po.ordered_qty;
    }
  }

  return {
    activeCount,
    cancelledCount,
    activeByCurrency: sumAmountsByCurrency(activeRows),
    cancelledByCurrency: sumAmountsByCurrency(cancelledRows),
    receivedQtyTotal: Math.round(receivedQtyTotal * 100) / 100,
    orderedQtyTotal: Math.round(orderedQtyTotal * 100) / 100,
  };
}

export function getPrimaryCurrency(
  rows: Array<{ currency_code: string }>,
  fallback = "EGP"
): string {
  const first = rows.find((r) => Boolean(r.currency_code))?.currency_code;
  return (first || fallback).toUpperCase();
}

export type ProjectSortField =
  | "project_code"
  | "contract_value"
  | "planned_budget"
  | "actual_cost"
  | "progress_percent";

export function sortProjects(
  projects: GoldProject[],
  field: ProjectSortField,
  direction: "asc" | "desc" = "desc"
): GoldProject[] {
  const mult = direction === "asc" ? 1 : -1;
  return [...projects].sort((a, b) => {
    if (field === "project_code") {
      return a.project_code.localeCompare(b.project_code) * mult;
    }
    return (a[field] - b[field]) * mult;
  });
}

export function summarizeAccountsByCategory(
  rows: Array<{
    account_category: string;
    total_debit: number;
    total_credit: number;
    balance: number;
  }>
): Array<{
  category: string;
  count: number;
  total_debit: number;
  total_credit: number;
  net_balance: number;
}> {
  const map = new Map<
    string,
    { category: string; count: number; total_debit: number; total_credit: number; net_balance: number }
  >();
  for (const r of rows) {
    const key = (r.account_category || "other").toLowerCase();
    const cur = map.get(key) ?? {
      category: key,
      count: 0,
      total_debit: 0,
      total_credit: 0,
      net_balance: 0,
    };
    cur.count += 1;
    cur.total_debit = Math.round((cur.total_debit + r.total_debit) * 100) / 100;
    cur.total_credit = Math.round((cur.total_credit + r.total_credit) * 100) / 100;
    cur.net_balance = Math.round((cur.net_balance + r.balance) * 100) / 100;
    map.set(key, cur);
  }
  return Array.from(map.values()).sort(
    (a, b) => Math.abs(b.total_debit - b.total_credit) - Math.abs(a.total_debit - a.total_credit)
  );
}
