import { NextResponse, type NextRequest } from "next/server";
import { isSameOrigin } from "@/lib/sameOrigin";
import { getToken } from "@/lib/session";
import { nudges } from "@/lib/voice";

/** The widget's badge: reminders built from the signed-in student's own data. */
export async function POST(request: NextRequest) {
  if (!isSameOrigin(request)) {
    return NextResponse.json({ detail: "Forbidden" }, { status: 403 });
  }
  const token = await getToken();
  if (!token) return NextResponse.json({ detail: "Not signed in" }, { status: 401 });
  const items = await nudges(token);
  if (items === null) return NextResponse.json({ detail: "Session expired" }, { status: 401 });
  return NextResponse.json({ nudges: items }, { headers: { "Cache-Control": "no-store" } });
}
