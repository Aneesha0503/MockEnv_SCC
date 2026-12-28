interface StatusBadgeProps {
  status: string;
}

export function StatusBadge({ status }: StatusBadgeProps) {
  const upper = status.toUpperCase();
  let cls = "badge-neutral";
  if (["READY", "PASS", "ACTIVE", "EXECUTED", "APPROVED", "PAID"].includes(upper)) {
    cls = "badge-success";
  } else if (["FAIL", "FAILED", "CANCELLED", "HELD"].includes(upper)) {
    cls = "badge-danger";
  } else if (["INITIALIZING", "PAUSED", "SUPERSEDED", "PART_PAID"].includes(upper)) {
    cls = "badge-warn";
  } else if (["EMPTY", "RECEIVED"].includes(upper)) {
    cls = "badge-info";
  }
  return <span className={`badge ${cls}`}>{upper}</span>;
}
