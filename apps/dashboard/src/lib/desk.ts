import "server-only";
import { maskId, type Role } from "./staff";

/** The orchestrator's staff API, called from this server only (it needs the internal key). */

export type Escalation = {
  id: string;
  session_id: string;
  reg_no: string;
  name: string;
  language: string;
  reason: "safety" | "asked_human" | "repeated_failures" | "frustration";
  priority: "NORMAL" | "HIGH";
  status: "OPEN" | "ACKNOWLEDGED";
  created_at: number;
  summary: string[];
  entities: Record<string, unknown>;
  trace: number[];
  suggested_action: string;
  acknowledged_by?: string;
};

export type Conversation = {
  session_id: string;
  reg_no: string;
  name: string;
  language: string;
  turns: number;
  last_said: string;
  last_intent: string;
  last_at: number;
  score: number;
  escalation_id: string | null;
};

export type Turn = {
  at: number;
  said: string;
  reply: string;
  intent: string;
  language: string;
  score: number;
  failed: boolean;
};

export function orchestratorUrl(): string {
  return process.env.ORCHESTRATOR_URL || "http://localhost:8002";
}

export function internalKey(): string {
  return process.env.INTERNAL_API_KEY || "dev-internal-key";
}

export async function desk<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${orchestratorUrl()}/staff/${path}`, {
    ...init,
    cache: "no-store",
    headers: { "X-Internal-Key": internalKey(), ...(init.headers ?? {}) },
    signal: AbortSignal.timeout(5000),
  });
  if (!res.ok) throw new Error(`Staff API ${path}: HTTP ${res.status}`);
  return (await res.json()) as T;
}

/** Masks every student ID in an object before it leaves the server (viewer accounts). */
export function forRole<T extends { reg_no?: string }>(item: T, role: Role): T {
  return item.reg_no ? { ...item, reg_no: maskId(item.reg_no, role) } : item;
}
