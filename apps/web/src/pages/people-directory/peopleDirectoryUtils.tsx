import type { PeopleListItem, PeopleStatus } from "../../api";

export function personDisplayName(p: Pick<PeopleListItem, "first_name" | "last_name">) {
  return [p.first_name, p.last_name].filter(Boolean).join(" ") || "—";
}

export function personInitials(p: Pick<PeopleListItem, "first_name" | "last_name">) {
  const a = (p.first_name || "?")[0];
  const b = (p.last_name || "?")[0];
  return (a + b).toUpperCase();
}

export function lifecyclePillClass(status: PeopleStatus | string): string {
  const u = String(status || "ACTIVE").toUpperCase();
  if (u === "DISABLED") return "pd-pill-off";
  if (u === "SUSPENDED") return "pd-pill-warn";
  return "pd-pill-ok";
}

export function lifecycleLabel(status: PeopleStatus | string): string {
  const u = String(status || "ACTIVE").toUpperCase();
  if (u === "DISABLED") return "Disabled";
  if (u === "SUSPENDED") return "Suspended";
  return "Active";
}

export function personTypeLabel(kind: string | null | undefined) {
  if (kind === "employee") return "Company";
  if (kind === "driver_inc") return "Driver Inc.";
  if (kind === "owner_operator") return "Owner-operator";
  return "—";
}
