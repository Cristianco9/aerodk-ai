import type { Metadata } from "next";

import { DashboardShell } from "@/features/dashboard/components/dashboard-shell";
import { PredictionCenter } from "@/features/predictions/components/prediction-center";

export const metadata: Metadata = { title: "Prediction center" };

export default function PredictionsPage() {
  return <DashboardShell><PredictionCenter /></DashboardShell>;
}
