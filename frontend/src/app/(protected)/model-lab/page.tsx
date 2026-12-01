import type { Metadata } from "next";

import { DashboardShell } from "@/features/dashboard/components/dashboard-shell";
import { ModelLab } from "@/features/model-lab/components/model-lab";

export const metadata: Metadata = { title: "Model laboratory" };

export default function ModelLabPage() {
  return <DashboardShell><ModelLab /></DashboardShell>;
}
