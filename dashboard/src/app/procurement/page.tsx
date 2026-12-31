import ProcurementAnalyticsView from "@/components/analytics/ProcurementAnalyticsView";
import goldSnapshot from "@/data/gold_snapshot.json";
import type { GoldSnapshot } from "@/types/gold";

export default function ProcurementPage() {
  return <ProcurementAnalyticsView snapshot={goldSnapshot as GoldSnapshot} />;
}
