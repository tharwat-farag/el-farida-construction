export function formatMoney(value: number, locale: string): string {
  return new Intl.NumberFormat(locale === "ar" ? "ar-EG" : "en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value);
}

export function formatCompact(value: number, locale: string): string {
  return new Intl.NumberFormat(locale === "ar" ? "ar-EG" : "en-US", {
    notation: "compact",
    maximumFractionDigits: 2,
  }).format(value);
}

export function formatTimestampUtc(iso: string | undefined, locale: string): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return `${new Intl.DateTimeFormat(locale === "ar" ? "ar-EG" : "en-US", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "UTC",
  }).format(d)} UTC`;
}

export function statusTone(status: string): "ok" | "info" | "warn" | "danger" | "neutral" {
  const s = status.toLowerCase();
  if (s === "completed" || s === "received" || s === "posted") return "ok";
  if (s === "in_progress" || s === "approved" || s === "partially_received") return "info";
  if (s === "on_hold" || s === "draft" || s === "planned") return "warn";
  if (s === "cancelled" || s === "rejected") return "danger";
  return "neutral";
}

export function humanizeLabel(value: string): string {
  return value.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function translateDomainLabel(value: string, isAr: boolean): string {
  const map: Record<string, { en: string; ar: string }> = {
    in_progress: { en: "In Progress", ar: "قيد التنفيذ" },
    completed: { en: "Completed", ar: "مكتمل" },
    on_hold: { en: "On Hold", ar: "معلق" },
    planned: { en: "Planned", ar: "مخطط" },
    cancelled: { en: "Cancelled", ar: "ملغي" },
    approved: { en: "Approved", ar: "معتمد" },
    draft: { en: "Draft", ar: "مسودة" },
    received: { en: "Received", ar: "مستلم" },
    partially_received: { en: "Partially Received", ar: "مستلم جزئياً" },
    contracting: { en: "Contracting", ar: "مقاولات" },
    development: { en: "Development", ar: "تطوير عقاري" },
    receipt: { en: "GRN Receipt", ar: "إضافة استلام" },
    issue: { en: "Site Issue", ar: "صرف موقع" },
    transfer_in: { en: "Transfer In", ar: "تحويل وارد" },
    transfer_out: { en: "Transfer Out", ar: "تحويل صادر" },
    adjustment_out: { en: "Adjustment Out", ar: "تسوية صرف" },
    adjustment_in: { en: "Adjustment In", ar: "تسوية إضافة" },
    reversal: { en: "Reversal", ar: "عكس حركة" },
    asset: { en: "Asset", ar: "أصول" },
    liability: { en: "Liability", ar: "التزامات" },
    equity: { en: "Equity", ar: "حقوق ملكية" },
    revenue: { en: "Revenue", ar: "إيرادات" },
    expense: { en: "Expense", ar: "مصروفات" },
  };
  const key = (value || "").toLowerCase();
  return map[key] ? (isAr ? map[key].ar : map[key].en) : humanizeLabel(value);
}

export function downloadCsv(filename: string, content: string): void {
  const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}
