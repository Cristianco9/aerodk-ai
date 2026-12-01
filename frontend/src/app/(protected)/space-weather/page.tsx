import type { Metadata } from "next";

import { DashboardShell } from "@/features/dashboard/components/dashboard-shell";
import { SpaceWeatherExplorer } from "@/features/space-weather/components/space-weather-explorer";

export const metadata: Metadata = { title: "Space weather explorer" };

export default function SpaceWeatherPage() {
  return <DashboardShell><SpaceWeatherExplorer /></DashboardShell>;
}
