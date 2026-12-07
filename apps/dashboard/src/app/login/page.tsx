import { LoginForm } from "./LoginForm";

export default function LoginPage() {
  return (
    <main className="mx-auto max-w-sm px-4 py-16">
      <h1 className="mb-1 text-2xl font-semibold">Staff sign in</h1>
      <p className="mb-6 text-sm text-slate-600">
        Conversations, hand-offs and system status for the VoiceServe assistant.
      </p>
      <LoginForm />
      <p className="mt-6 rounded bg-amber-50 p-3 text-xs text-amber-900">
        Demo accounts: <b>admin</b> / Staff@1234 (sees student IDs) and <b>viewer</b> /
        Staff@1234 (IDs masked). Synthetic data only.
      </p>
    </main>
  );
}
