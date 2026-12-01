import type { Metadata } from "next";

import { DashboardShell } from "@/features/dashboard/components/dashboard-shell";
import { SatelliteExplorer } from "@/features/satellites/components/satellite-explorer";

export const metadata: Metadata = { title: "Satellite explorer" };

export default function SatellitesPage() {
  return <DashboardShell><SatelliteExplorer /></DashboardShell>;
}
