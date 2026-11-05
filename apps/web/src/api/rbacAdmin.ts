import { API_BASE, fetchWithTenant } from "../api";

const RBAC_BASE = `${API_BASE}/admin/rbac`;

export type RbacMatrixItem = {
  id: string;
  area: string;
  name: string;
  description: string;
  type: string;
  tag: string | null;
  known_gap: boolean;
};

export type RbacPolicy = {
  id: number;
  name: string;
  description: string | null;
  kind: string;
  locked: boolean;
  cells: Record<string, string>;
  member_count: number;
  updated_at: string;
};

export type RbacMatrixResponse = {
  items: RbacMatrixItem[];
  policies: RbacPolicy[];
  known_gaps: { id: string; item_id: string; summary: string }[];
};

export type RbacAuditEntry = {
  id: number;
  event_at: string;
  actor_label: string;
  action: string;
  summary: string;
  entity_label: string;
};

export type RbacErrorCode =
  | "RBAC_NOT_INSTALLED"
  | "STALE_POLICY"
  | "POLICY_LOCKED"
  | "POLICY_IN_USE"
  | "POLICY_NAME_CONFLICT"
  | "POLICY_NOT_FOUND";

export class RbacApiError extends Error {
  status: number;
  code?: RbacErrorCode;

  constructor(status: number, message: string, code?: RbacErrorCode) {
    super(message);
    this.name = "RbacApiError";
    this.status = status;
    this.code = code;
  }
}

async function rbacJson<T>(res: Response): Promise<T> {
  if (res.ok) {
    return res.json() as Promise<T>;
  }
  const text = await res.text();
  let message = text || res.statusText;
  let code: RbacErrorCode | undefined;
  try {
    const outer = JSON.parse(text) as { detail?: unknown };
    const d = outer.detail;
    if (typeof d === "string") {
      message = d;
    } else if (d && typeof d === "object" && !Array.isArray(d)) {
      const rec = d as Record<string, unknown>;
      if (typeof rec.code === "string") code = rec.code as RbacErrorCode;
      if (typeof rec.detail === "string") message = rec.detail;
    }
  } catch {
    /* keep raw */
  }
  throw new RbacApiError(res.status, message, code);
}

export async function fetchRbacMatrix(): Promise<RbacMatrixResponse> {
  const res = await fetchWithTenant(`${RBAC_BASE}/matrix`);
  return rbacJson<RbacMatrixResponse>(res);
}

export async function postRbacSeed(): Promise<{ created: string[] }> {
  const res = await fetchWithTenant(`${RBAC_BASE}/seed`, { method: "POST" });
  return rbacJson(res);
}

export async function postRbacPolicy(body: {
  name: string;
  copy_from_policy_id: number;
  description?: string | null;
}): Promise<{ id: number; name: string }> {
  const res = await fetchWithTenant(`${RBAC_BASE}/policies`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return rbacJson(res);
}

export async function putRbacPolicy(
  policyId: number,
  body: {
    cells?: Record<string, string>;
    name?: string | null;
    description?: string | null;
    expected_updated_at: string;
  },
): Promise<{ id: number; updated_at: string }> {
  const res = await fetchWithTenant(`${RBAC_BASE}/policies/${policyId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return rbacJson(res);
}

export async function fetchRbacAudit(limit = 100): Promise<{ items: RbacAuditEntry[] }> {
  const res = await fetchWithTenant(`${RBAC_BASE}/audit?limit=${limit}`);
  return rbacJson(res);
}

export function stalePolicyUserMessage(): string {
  return "Someone else changed this policy. Reloaded.";
}

export function policyLockedUserMessage(apiMessage: string): string {
  return apiMessage || "This policy is locked.";
}
