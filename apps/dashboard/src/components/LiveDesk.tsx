"use client";

import Link from "next/link";
import { useEffect, useState, useTransition } from "react";
import { acknowledge } from "@/app/actions";
import type { Conversation, Escalation } from "@/lib/desk";

const LANG: Record<string, string> = { en: "English", hi: "Hindi", hinglish: "Hinglish", pa: "Punjabi" };
const REASON: Record<Escalation["reason"], string> = {
  safety: "Safety concern",
  asked_human: "Asked for a person",
  repeated_failures: "Assistant couldn't help",
  frustration: "Frustrated",
};

function time(at: number): string {
  return new Date(at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function Trace({ values }: { values: number[] }) {
  // A tiny bar per turn: the frustration score across the conversation.
  return (
    <span className="inline-flex h-5 items-end gap-0.5" aria-label={`Frustration by turn: ${values.join(", ")}`}>
      {values.map((v, i) => (
        <span key={i} className={`w-1.5 rounded-sm ${v >= 0.65 ? "bg-rose-500" : v >= 0.35 ? "bg-amber-400" : "bg-teal-500"}`}
          style={{ height: `${Math.max(12, v * 100)}%` }} />
      ))}
    </span>
  );
}

function HandoffCard({ e, role }: { e: Escalation; role: string }) {
  const [pending, start] = useTransition();
  const urgent = e.priority === "HIGH";
  return (
    <article data-testid="handoff-card"
      className={`rounded-lg border bg-white p-4 shadow-sm ${urgent ? "border-rose-400 ring-1 ring-rose-300" : "border-slate-200"} ${e.status !== "OPEN" ? "opacity-60" : ""}`}>
      <header className="mb-2 flex flex-wrap items-center gap-2">
        {urgent && <span className="rounded bg-rose-600 px-2 py-0.5 text-xs font-bold text-white">URGENT</span>}
        <span className="text-sm font-semibold">{REASON[e.reason]}</span>
        <span className="text-xs text-slate-500">
          {e.name} · {e.reg_no} · {LANG[e.language] ?? e.language} · {time(e.created_at)}
        </span>
        <span className={`ml-auto rounded px-2 py-0.5 text-xs font-medium ${e.status === "OPEN" ? "bg-amber-100 text-amber-900" : "bg-emerald-100 text-emerald-900"}`}>
          {e.status === "OPEN" ? "Open" : `Acknowledged by ${e.acknowledged_by ?? "staff"}`}
        </span>
      </header>
      <ul className="mb-3 space-y-0.5 text-sm text-slate-800">
        {e.summary.map((line, i) => <li key={i}>{line}</li>)}
      </ul>
      {Object.keys(e.entities).length > 0 && (
        <p className="mb-2 text-xs text-slate-600">
          Details: {Object.entries(e.entities).map(([k, v]) => `${k.replace("_", " ")}: ${String(v)}`).join(" · ")}
        </p>
      )}
      <p className="mb-3 rounded bg-slate-50 px-3 py-2 text-sm"><b>Next step:</b> {e.suggested_action}</p>
      <footer className="flex items-center gap-3">
        <Trace values={e.trace} />
        <Link href={`/conversations/${e.session_id}`} className="text-sm text-teal-700 underline">
          Open conversation
        </Link>
        {e.status === "OPEN" && role === "admin" && (
          <button disabled={pending} onClick={() => start(() => acknowledge(e.id))}
            className="ml-auto rounded bg-teal-700 px-3 py-1.5 text-sm font-semibold text-white disabled:opacity-60">
            {pending ? "Saving…" : "Acknowledge"}
          </button>
        )}
      </footer>
    </article>
  );
}

export function LiveDesk(props: {
  role: string;
  initialEscalations: Escalation[];
  initialConversations: Conversation[];
  error: string | null;
}) {
  const [escalations, setEscalations] = useState(props.initialEscalations);
  const [conversations, setConversations] = useState(props.initialConversations);
  const [live, setLive] = useState(false);

  useEffect(() => {
    const source = new EventSource("/api/stream");
    source.onopen = () => setLive(true);
    source.onerror = () => setLive(false);
    source.onmessage = (msg) => {
      const event = JSON.parse(msg.data);
      if (event.type === "escalation") {
        const esc = event as Escalation;
        setEscalations((list) => [esc, ...list.filter((x) => x.id !== esc.id)]);
      } else if (event.type === "turn") {
        const conv = event as Conversation;
        setConversations((list) => [conv, ...list.filter((x) => x.session_id !== conv.session_id)]);
      }
    };
    return () => source.close();
  }, []);

  const open = escalations.filter((e) => e.status === "OPEN");
  const ordered = [...open.filter((e) => e.priority === "HIGH"), ...open.filter((e) => e.priority !== "HIGH"),
    ...escalations.filter((e) => e.status !== "OPEN")];

  return (
    <div className="grid gap-8 lg:grid-cols-[1fr_1fr]">
      <section>
        <h2 className="mb-3 flex items-center gap-2 text-lg font-semibold">
          Hand-offs <span className="rounded-full bg-amber-100 px-2 text-sm text-amber-900">{open.length} open</span>
          <span className={`ml-auto text-xs ${live ? "text-emerald-700" : "text-slate-500"}`}>{live ? "● Live" : "○ Connecting…"}</span>
        </h2>
        {props.error && <p className="mb-3 text-sm text-rose-700">Couldn&apos;t reach the assistant: {props.error}</p>}
        {ordered.length === 0 ? (
          <p className="rounded-lg border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500">
            No hand-offs yet. They appear here when a student asks for a person, sounds frustrated,
            raises a safety concern, or the assistant can&apos;t help twice in a row.
          </p>
        ) : (
          <div className="space-y-3">{ordered.map((e) => <HandoffCard key={e.id} e={e} role={props.role} />)}</div>
        )}
      </section>
      <section>
        <h2 className="mb-3 text-lg font-semibold">Live conversations</h2>
        <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
          {conversations.length === 0 && <li className="p-4 text-sm text-slate-500">No conversations yet.</li>}
          {conversations.map((c) => (
            <li key={c.session_id} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 px-4 py-3">
              <Link href={`/conversations/${c.session_id}`} className="font-medium text-teal-800 underline">{c.name}</Link>
              <span className="text-xs text-slate-500">{c.reg_no} · {LANG[c.language] ?? c.language} · {c.turns} turns · {time(c.last_at)}</span>
              {c.escalation_id && <span className="rounded bg-rose-100 px-1.5 text-xs text-rose-800">handed off</span>}
              <span className="ml-auto"><Trace values={[c.score]} /></span>
              <span className="basis-full truncate text-sm text-slate-700">“{c.last_said}” → {c.last_intent}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
