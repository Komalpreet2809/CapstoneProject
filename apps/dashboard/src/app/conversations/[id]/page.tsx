import Link from "next/link";
import { Suspense } from "react";
import { type Conversation, desk, forRole, type Turn } from "@/lib/desk";
import { requireStaff } from "@/lib/staff";

async function History({ params }: { params: Promise<{ id: string }> }) {
  const staff = await requireStaff();
  const { id } = await params;
  let conv: (Conversation & { history: Turn[] }) | null = null;
  try {
    conv = await desk<Conversation & { history: Turn[] }>(`conversations/${encodeURIComponent(id)}`);
  } catch {
    conv = null;
  }
  if (!conv) return <p className="text-sm text-slate-600">This conversation has expired or doesn&apos;t exist.</p>;
  const c = forRole(conv, staff.role);
  return (
    <>
      <h1 className="mb-1 text-2xl font-semibold">{c.name}</h1>
      <p className="mb-6 text-sm text-slate-600">{c.reg_no} · {c.turns} turns · language {c.language}</p>
      <ol className="space-y-3">
        {c.history.map((t, i) => (
          <li key={i} className={`rounded-lg border bg-white p-3 ${t.failed ? "border-amber-300" : "border-slate-200"}`}>
            <p className="text-sm"><b>Student:</b> {t.said}</p>
            <p className="mt-1 text-sm text-slate-700"><b>Assistant:</b> {t.reply}</p>
            <p className="mt-1 text-xs text-slate-500">
              {new Date(t.at * 1000).toLocaleString()} · {t.intent} · frustration {t.score.toFixed(2)}
              {t.failed ? " · couldn't help" : ""}
            </p>
          </li>
        ))}
      </ol>
    </>
  );
}

export default function ConversationPage({ params }: { params: Promise<{ id: string }> }) {
  return (
    <main className="mx-auto max-w-3xl px-4 py-8">
      <Link href="/" className="mb-4 inline-block text-sm text-teal-700 underline">← Back to the desk</Link>
      <Suspense fallback={<p className="text-sm text-slate-500">Loading…</p>}>
        <History params={params} />
      </Suspense>
    </main>
  );
}
