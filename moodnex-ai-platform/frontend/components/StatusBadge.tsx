import type { InsightStatus } from "@/lib/api";

type StatusBadgeProps = {
  status: InsightStatus | string;
};

const statusLabels: Record<string, string> = {
  open: "Open",
  in_progress: "In progress",
  resolved: "Resolved",
  dismissed: "Dismissed"
};

export default function StatusBadge({ status }: StatusBadgeProps) {
  return (
    <span className={`status-badge status-badge--${status}`}>
      {statusLabels[status] ?? status}
    </span>
  );
}
