import InventoryAnalyticsView from "@/components/analytics/InventoryAnalyticsView";
import goldSnapshot from "@/data/gold_snapshot.json";
import type { GoldSnapshot } from "@/types/gold";

export default function InventoryPage() {
  return <InventoryAnalyticsView snapshot={goldSnapshot as GoldSnapshot} />;
}
