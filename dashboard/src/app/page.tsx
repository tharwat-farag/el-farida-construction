import AnalyticsDashboard from "@/components/AnalyticsDashboard";
import goldSnapshot from "@/data/gold_snapshot.json";
import type { GoldSnapshot } from "@/types/gold";

export default function HomePage() {
  return <AnalyticsDashboard snapshot={goldSnapshot as GoldSnapshot} />;
}
