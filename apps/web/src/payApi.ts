import { API_BASE, fetchWithTenant } from "@/api";

export type TripWork = {
  trip_id: number;
  trip_number: string;
  loads: { id: number; load_number: string }[];
  miles: {
    id: number;
    load_id: number | null;
    movement: "loaded" | "empty";
    miles: string;
    origin: string;
    destination: string;
    provenance: string;
  }[];
  hours: { id: number; started_at: string; ended_at: string; provenance: string }[];
};

export type PodReview = { id: number; pod_evidence_id: number; decision: "cleared" | "rejected"; reviewed_at: string };

export type PayRunSummary = { id: number; period_start: string; period_end: string; voided: boolean };

export type PayStatement = {
  id: number;
  person_id: number;
  name: string;
  terms: Record<string, string | null>;
  blockers: string[];
  settlement_status: "blocked" | "not_evaluated";
  settlement_reason: string;
  lines: {
    kind: "earning" | "deduction";
    source_module: string;
    source_id: number;
    description: string;
    quantity: string | null;
    rate: string | null;
    amount: string;
    currency: string | null;
  }[];
  totals: { currency: string | null; earnings: string; deductions: string }[];
  records: {
    trips: {
      trip_number: string;
      loads: string[];
      loaded_miles: string;
      empty_miles: string;
      hours: string;
      pods: { load_id: number; pod_id: number; name: string | null }[];
    }[];
    fuel: {
      id: number;
      date: string;
      unit: string | null;
      product: string | null;
      site: string | null;
      quantity: string | null;
      quantity_unit: string | null;
      amount: string | null;
      currency: string | null;
      bvd_import_id: string | null;
    }[];
    tolls: { id: number; date: string; agency: string | null; plate: string | null; amount: string; currency: string | null }[];
  };
};

export type PayRun = PayRunSummary & { status: "draft"; statements: PayStatement[] };

/** Open a source PDF (BVD invoice or POD) in a new tab. */
export async function openSourcePdf(path: string) {
  const tab = window.open("", "_blank");
  const res = await fetchWithTenant(`${API_BASE}${path}`);
  if (!res.ok) {
    tab?.close();
    throw new Error((await res.text()) || res.statusText);
  }
  const url = URL.createObjectURL(new Blob([await res.arrayBuffer()], { type: "application/pdf" }));
  if (tab) tab.location.href = url;
}

async function call<T>(path: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<T> {
  const res = await fetchWithTenant(`${API_BASE}${path}`, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) throw new Error((await res.text()) || res.statusText);
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

export const getTripWork = (tripId: number) => call<TripWork>(`/trips/${tripId}/work`);
export const addTripMiles = (tripId: number, body: unknown) => call<TripWork>(`/trips/${tripId}/miles`, body);
export const addTripHours = (tripId: number, body: unknown) => call<TripWork>(`/trips/${tripId}/hours`, body);
export const voidTripMiles = (id: number) => call<void>(`/trip-miles/${id}/void`, undefined, "POST");
export const voidWorkHours = (id: number) => call<void>(`/work-hours/${id}/void`, undefined, "POST");

export const getPodReviews = (loadId: number) => call<{ items: PodReview[] }>(`/loads/${loadId}/pod-reviews`);
export const addPodReview = (loadId: number, podId: number, decision: "cleared" | "rejected") =>
  call<{ items: PodReview[] }>(`/loads/${loadId}/pod/${podId}/review`, { decision });

export const listPayRuns = () => call<{ items: PayRunSummary[] }>("/pay-runs");
export const getPayRun = (id: number) => call<PayRun>(`/pay-runs/${id}`);
export const createPayRun = (period_start: string, period_end: string, bank_rate_usd_cad?: string) =>
  call<PayRun>("/pay-runs", { period_start, period_end, ...(bank_rate_usd_cad ? { bank_rate_usd_cad } : {}) });
export const voidPayRun = (id: number) => call<PayRun>(`/pay-runs/${id}/void`, undefined, "POST");

export type PayCharge = {
  id: number;
  person_id: number;
  person_name: string;
  type: string;
  reason: string;
  total: string;
  per_pay: string;
  currency: "CAD" | "USD";
  start_date: string;
  paid: string;
  left: string;
  status: "open" | "paid" | "cancelled";
  cancel_reason: string | null;
  history: { pay_run_id: number; period_start: string; period_end: string; amount: string }[];
};

export type PayCharges = { items: PayCharge[]; types: string[] };

export const listPayCharges = () => call<PayCharges>("/pay-charges");
export const addPayCharge = (body: unknown) => call<PayCharges>("/pay-charges", body);
export const cancelPayCharge = (id: number, reason: string) => call<PayCharges>(`/pay-charges/${id}/cancel`, { reason });
