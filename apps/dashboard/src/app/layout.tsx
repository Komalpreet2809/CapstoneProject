import type { Metadata } from "next";
import Link from "next/link";
import { logout } from "./actions";
import "./globals.css";

export const metadata: Metadata = {
  title: "VoiceServe Staff",
  description: "Staff dashboard for VoiceServe: hand-offs, live conversations, system status",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">
        <header className="border-b border-slate-200 bg-white">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-4 px-4 py-3">
            <span className="text-lg font-semibold">VoiceServe Staff</span>
            <nav className="flex gap-4 text-sm">
              <Link href="/" className="text-teal-800 hover:underline">Desk</Link>
              <Link href="/status" className="text-teal-800 hover:underline">System status</Link>
            </nav>
            <span className="ml-auto rounded bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-900">
              Demo – synthetic data
            </span>
            <form action={logout}>
              <button className="text-sm text-slate-600 hover:underline">Sign out</button>
            </form>
          </div>
        </header>
        {children}
      </body>
    </html>
  );
}
