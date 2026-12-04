import type { Metadata } from "next";

import { DashboardShell } from "@/features/dashboard/components/dashboard-shell";

export const metadata: Metadata = { title: "Inicio" };

export default function DashboardPage() {
  return <DashboardShell />;
}
