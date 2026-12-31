import ExecutiveDashboard from "@/components/executive/ExecutiveDashboard";
import goldSnapshot from "@/data/gold_snapshot.json";
import type { GoldSnapshot } from "@/types/gold";

export default function HomePage() {
  return <ExecutiveDashboard snapshot={goldSnapshot as GoldSnapshot} />;
}
