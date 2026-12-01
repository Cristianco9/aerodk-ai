import type { Metadata } from "next";

import { DashboardShell } from "@/features/dashboard/components/dashboard-shell";
import { DatasetManager } from "@/features/datasets/components/dataset-manager";

export const metadata: Metadata = { title: "Dataset management" };

export default function DatasetsPage() {
  return <DashboardShell><DatasetManager /></DashboardShell>;
}
