import type { PeopleDetail } from "../../api";
import type { PersonTabId } from "./constants";

export type AttentionLevel = "bad" | "warn" | "info";

/** Attention dots for blade nav from data already on the person record (no invented data). */
export function computePersonAttentionDots(detail: PeopleDetail | null | undefined): Partial<Record<PersonTabId, AttentionLevel>> {
  const dots: Partial<Record<PersonTabId, AttentionLevel>> = {};
  if (!detail) return dots;

  const licExp = detail.license_expiry || detail.driver_profile?.license_expiry;
  if (licExp) {
    const d = new Date(licExp);
    if (!Number.isNaN(d.getTime())) {
      const days = (d.getTime() - Date.now()) / (86400 * 1000);
      if (days < 0) dots.compliance = "bad";
      else if (days < 45) dots.compliance = dots.compliance ?? "warn";
    }
  }

  const dotExp = detail.dot_medical_card_expiry;
  if (dotExp) {
    const d = new Date(dotExp);
    if (!Number.isNaN(d.getTime())) {
      const days = (d.getTime() - Date.now()) / (86400 * 1000);
      if (days < 0) dots.compliance = "bad";
      else if (days < 45) dots.compliance = dots.compliance ?? "warn";
    }
  }

  if (detail.status === "SUSPENDED") dots.employment = "warn";
  if (!detail.agree_dot_compliance || !detail.agree_background_check || !detail.agree_info_accurate) {
    dots.agreements = dots.agreements ?? "warn";
  }

  return dots;
}
