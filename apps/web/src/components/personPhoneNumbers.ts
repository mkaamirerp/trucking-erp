export type PersonPhoneKind = "mobile" | "home" | "work" | "whatsapp";

export type PersonPhoneRow = {
  id: string;
  kind: PersonPhoneKind;
  number: string;
};

export const PERSON_PHONE_KINDS: PersonPhoneKind[] = ["mobile", "home", "work", "whatsapp"];

export const PERSON_PHONE_KIND_LABEL: Record<PersonPhoneKind, string> = {
  mobile: "Mobile",
  home: "Home",
  work: "Work",
  whatsapp: "WhatsApp",
};

export type PersonPhoneFields = {
  phone?: string | null;
  mobile_phone?: string | null;
  home_phone?: string | null;
  work_phone?: string | null;
};

let _phoneRowSeq = 0;

export function newPhoneRow(kind: PersonPhoneKind = "mobile", number = ""): PersonPhoneRow {
  _phoneRowSeq += 1;
  return { id: `ph-${_phoneRowSeq}`, kind, number };
}

export type PersonPhoneIntakeFields = PersonPhoneFields & {
  whatsapp_phone?: string | null;
};

/** Applicant intake / legacy single ``phone`` → editor rows. */
export function phoneRowsFromIntake(intake: PersonPhoneIntakeFields): PersonPhoneRow[] {
  const mobile = (intake.mobile_phone ?? "").trim();
  const legacy = (intake.phone ?? "").trim();
  const whatsapp = (intake.whatsapp_phone ?? "").trim();
  return phoneRowsFromFields({
    mobile_phone: mobile || (whatsapp ? "" : legacy),
    home_phone: intake.home_phone,
    work_phone: intake.work_phone,
    phone: whatsapp,
  });
}

/** Build editor rows from stored person / intake columns (WhatsApp → legacy ``phone``). */
export function phoneRowsFromFields(fields: PersonPhoneFields): PersonPhoneRow[] {
  const rows: PersonPhoneRow[] = [];
  const add = (kind: PersonPhoneKind, num: string | null | undefined) => {
    const t = (num ?? "").trim();
    if (t) rows.push(newPhoneRow(kind, t));
  };
  add("mobile", fields.mobile_phone);
  add("home", fields.home_phone);
  add("work", fields.work_phone);
  add("whatsapp", fields.phone);
  if (rows.length === 0) {
    return [newPhoneRow("mobile", "")];
  }
  return rows;
}

/** Map editor rows back to API / DB columns. At most one number per kind (last wins). */
export function fieldsFromPhoneRows(rows: PersonPhoneRow[]): Required<PersonPhoneFields> {
  const out: Required<PersonPhoneFields> = {
    phone: null,
    mobile_phone: null,
    home_phone: null,
    work_phone: null,
  };
  for (const row of rows) {
    const n = row.number.trim();
    if (!n) continue;
    switch (row.kind) {
      case "mobile":
        out.mobile_phone = n;
        break;
      case "home":
        out.home_phone = n;
        break;
      case "work":
        out.work_phone = n;
        break;
      case "whatsapp":
        out.phone = n;
        break;
      default:
        break;
    }
  }
  return out;
}

/** First non-empty number (for required-phone checks on applicant forms). */
export function firstNonEmptyPhone(rows: PersonPhoneRow[]): string {
  for (const row of rows) {
    const t = row.number.trim();
    if (t) return t;
  }
  return "";
}

export function usedPhoneKinds(rows: PersonPhoneRow[], exceptId?: string): Set<PersonPhoneKind> {
  const used = new Set<PersonPhoneKind>();
  for (const row of rows) {
    if (exceptId && row.id === exceptId) continue;
    if (row.number.trim()) used.add(row.kind);
  }
  return used;
}

export function nextAvailablePhoneKind(rows: PersonPhoneRow[]): PersonPhoneKind {
  const used = usedPhoneKinds(rows);
  return PERSON_PHONE_KINDS.find((k) => !used.has(k)) ?? "mobile";
}

/** Applicant intake: keep legacy ``phone`` as primary mobile/dispatch fallback. */
export function applicantIntakePhonesFromRows(rows: PersonPhoneRow[]): Record<string, string | null> {
  const f = fieldsFromPhoneRows(rows);
  const legacyPrimary =
    f.mobile_phone?.trim() || f.phone?.trim() || f.home_phone?.trim() || f.work_phone?.trim() || null;
  return {
    phone: legacyPrimary,
    mobile_phone: f.mobile_phone?.trim() || null,
    home_phone: f.home_phone?.trim() || null,
    work_phone: f.work_phone?.trim() || null,
    whatsapp_phone: f.phone?.trim() || null,
  };
}
