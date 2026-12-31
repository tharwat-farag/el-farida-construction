import DataPlatformView from "@/components/analytics/DataPlatformView";
import observabilitySnapshot from "@/data/observability_snapshot.json";
import type { ObservabilitySnapshot } from "@/types/observability";

export default function DataPlatformPage() {
  return <DataPlatformView snapshot={observabilitySnapshot as ObservabilitySnapshot} />;
}
