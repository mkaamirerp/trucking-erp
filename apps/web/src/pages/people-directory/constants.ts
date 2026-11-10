import { OPS } from "../../routes";

export const PEOPLE_DIR = {
  overview: OPS.PEOPLE,
  directory: `${OPS.PEOPLE}/directory`,
  newHires: `${OPS.PEOPLE}/new-hires`,
  groups: `${OPS.PEOPLE}/groups`,
  roles: `${OPS.PEOPLE}/roles`,
  terminated: `${OPS.PEOPLE}/terminated`,
  audit: `${OPS.PEOPLE}/audit`,
  signIns: `${OPS.PEOPLE}/sign-ins`,
  legacy: `${OPS.PEOPLE}/legacy`,
  person: (id: number | string, tab?: string) =>
    tab ? `${OPS.PEOPLE}/${id}/${tab}` : `${OPS.PEOPLE}/${id}`,
  legacyPerson: (id: number | string) => `${OPS.PEOPLE}/legacy/${id}`,
} as const;

export const PERSON_TABS = [
  { id: "overview", label: "Overview", group: "" },
  { id: "compliance", label: "Person & compliance", group: "From the application" },
  { id: "personal", label: "Personal information", group: "" },
  { id: "work", label: "Work history & references", group: "" },
  { id: "documents", label: "Documents", group: "" },
  { id: "agreements", label: "Agreements", group: "" },
  { id: "employment", label: "Employment & lifecycle", group: "HR" },
  { id: "security", label: "Account & security", group: "Sign-in & access" },
  { id: "access", label: "Roles & access", group: "" },
  { id: "groups", label: "Groups", group: "" },
  { id: "activity", label: "Activity", group: "History" },
  { id: "application", label: "Application", group: "" },
  { id: "classic", label: "Full record (classic)", group: "" },
] as const;

export type PersonTabId = (typeof PERSON_TABS)[number]["id"];
