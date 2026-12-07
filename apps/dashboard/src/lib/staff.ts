import "server-only";
import { createHmac, timingSafeEqual } from "node:crypto";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";

/**
 * Staff sign-in for the dashboard. Accounts come from STAFF_ACCOUNTS ("user:password:role,...");
 * the demo defaults are for a synthetic-data demo only. The session cookie is httpOnly and
 * signed with STAFF_SESSION_SECRET, so its role can't be edited in the browser.
 */

export type Role = "admin" | "viewer";
export type Staff = { user: string; role: Role };

const COOKIE = "vs_staff";
const HOURS = 8;
const DEMO_ACCOUNTS = "admin:Staff@1234:admin,viewer:Staff@1234:viewer";

function secret(): string {
  return process.env.STAFF_SESSION_SECRET || "dev-staff-session-secret";
}

function accounts(): { user: string; password: string; role: Role }[] {
  return (process.env.STAFF_ACCOUNTS || DEMO_ACCOUNTS)
    .split(",")
    .map((a) => a.trim().split(":"))
    .filter((p) => p.length === 3 && (p[2] === "admin" || p[2] === "viewer"))
    .map(([user, password, role]) => ({ user: user!, password: password!, role: role as Role }));
}

function sign(payload: string): string {
  return createHmac("sha256", secret()).update(payload).digest("base64url");
}

function safeEqual(a: string, b: string): boolean {
  const x = Buffer.from(a);
  const y = Buffer.from(b);
  return x.length === y.length && timingSafeEqual(x, y);
}

export function checkPassword(user: string, password: string): Staff | null {
  const account = accounts().find((a) => a.user === user);
  if (!account || !safeEqual(account.password, password)) return null;
  return { user: account.user, role: account.role };
}

export async function startSession(staff: Staff): Promise<void> {
  const expires = Date.now() + HOURS * 3600_000;
  const payload = Buffer.from(JSON.stringify({ ...staff, exp: expires })).toString("base64url");
  (await cookies()).set(COOKIE, `${payload}.${sign(payload)}`, {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.SESSION_COOKIE_SECURE === "true",
    path: "/",
    expires: new Date(expires),
  });
}

export async function endSession(): Promise<void> {
  (await cookies()).delete(COOKIE);
}

export async function currentStaff(): Promise<Staff | null> {
  const raw = (await cookies()).get(COOKIE)?.value;
  if (!raw) return null;
  const [payload, signature] = raw.split(".");
  if (!payload || !signature || !safeEqual(sign(payload), signature)) return null;
  try {
    const data = JSON.parse(Buffer.from(payload, "base64url").toString());
    if (typeof data.exp !== "number" || data.exp < Date.now()) return null;
    if (data.role !== "admin" && data.role !== "viewer") return null;
    return { user: String(data.user), role: data.role };
  } catch {
    return null;
  }
}

export async function requireStaff(): Promise<Staff> {
  const staff = await currentStaff();
  if (!staff) redirect("/login");
  return staff;
}

/** Rule 11 for people too: viewers see only the last two characters of a student ID. */
export function maskId(id: string, role: Role): string {
  return role === "admin" ? id : `****${id.slice(-2)}`;
}
