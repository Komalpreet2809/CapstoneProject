"use server";

import { redirect } from "next/navigation";
import { desk } from "@/lib/desk";
import { checkPassword, endSession, requireStaff, startSession } from "@/lib/staff";

export type LoginState = { error?: string };

export async function login(_: LoginState, form: FormData): Promise<LoginState> {
  const staff = checkPassword(String(form.get("user") ?? ""), String(form.get("password") ?? ""));
  if (!staff) return { error: "Wrong username or password." };
  await startSession(staff);
  redirect("/");
}

export async function logout(): Promise<void> {
  await endSession();
  redirect("/login");
}

export async function acknowledge(id: string): Promise<void> {
  const staff = await requireStaff();
  // The button is hidden for viewers, but a server action can be called directly.
  if (staff.role !== "admin") throw new Error("Only admins can acknowledge hand-offs.");
  await desk(`escalations/${encodeURIComponent(id)}/ack?by=${encodeURIComponent(staff.user)}`, {
    method: "POST",
  });
}
