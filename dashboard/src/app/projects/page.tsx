import ProjectsAnalyticsView from "@/components/analytics/ProjectsAnalyticsView";
import goldSnapshot from "@/data/gold_snapshot.json";
import type { GoldSnapshot } from "@/types/gold";

export default function ProjectsPage() {
  return <ProjectsAnalyticsView snapshot={goldSnapshot as GoldSnapshot} />;
}
