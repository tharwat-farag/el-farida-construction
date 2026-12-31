import FinanceAnalyticsView from "@/components/analytics/FinanceAnalyticsView";
import goldSnapshot from "@/data/gold_snapshot.json";
import type { GoldSnapshot } from "@/types/gold";

export default function FinancePage() {
  return <FinanceAnalyticsView snapshot={goldSnapshot as GoldSnapshot} />;
}
