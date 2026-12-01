import type { Metadata } from "next";

import { DashboardShell } from "@/features/dashboard/components/dashboard-shell";
import { OrbitalExplorer } from "@/features/orbital-data/components/orbital-explorer";

export const metadata: Metadata = { title: "Orbital data explorer" };

export default function OrbitalDataPage() {
  return <DashboardShell><OrbitalExplorer /></DashboardShell>;
}
