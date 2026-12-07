import { Suspense } from "react";
import { LiveDesk } from "@/components/LiveDesk";
import { type Conversation, desk, type Escalation, forRole } from "@/lib/desk";
import { requireStaff } from "@/lib/staff";

async function Desk() {
  const staff = await requireStaff();
  let escalations: Escalation[] = [];
  let conversations: Conversation[] = [];
  let error: string | null = null;
  try {
    [escalations, conversations] = await Promise.all([
      desk<Escalation[]>("escalations"),
      desk<Conversation[]>("conversations"),
    ]);
  } catch (err) {
    error = err instanceof Error ? err.message : String(err);
  }
  return (
    <LiveDesk
      role={staff.role}
      initialEscalations={escalations.map((e) => forRole(e, staff.role))}
      initialConversations={conversations.map((c) => forRole(c, staff.role))}
      error={error}
    />
  );
}

export default function Home() {
  return (
    <main className="mx-auto max-w-6xl px-4 py-8">
      <h1 className="mb-1 text-2xl font-semibold">Assistant desk</h1>
      <p className="mb-6 text-sm text-slate-600">
        Hand-offs from the voice assistant and live student conversations. Updates appear as they
        happen.
      </p>
      <Suspense fallback={<p className="text-sm text-slate-500">Loading the desk…</p>}>
        <Desk />
      </Suspense>
    </main>
  );
}
