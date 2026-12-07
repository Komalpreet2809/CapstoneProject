import { internalKey, orchestratorUrl } from "@/lib/desk";
import { currentStaff, maskId } from "@/lib/staff";

/**
 * Live updates for the desk: the orchestrator's staff event stream, passed through this server
 * (the browser never holds the internal key) with student IDs masked for viewer accounts.
 */
export async function GET(request: Request) {
  const staff = await currentStaff();
  if (!staff) return new Response("Not signed in", { status: 401 });
  const upstream = await fetch(`${orchestratorUrl()}/staff/stream`, {
    headers: { "X-Internal-Key": internalKey() },
    signal: request.signal,
  }).catch(() => null);
  if (!upstream?.ok || !upstream.body) return new Response("Stream unavailable", { status: 502 });

  const decoder = new TextDecoder();
  const encoder = new TextEncoder();
  let buffered = "";
  const masked = upstream.body.pipeThrough(
    new TransformStream<Uint8Array, Uint8Array>({
      transform(chunk, controller) {
        buffered += decoder.decode(chunk, { stream: true });
        const events = buffered.split("\n\n");
        buffered = events.pop() ?? "";
        for (const event of events) {
          if (!event.startsWith("data: ")) {
            controller.enqueue(encoder.encode(`${event}\n\n`)); // comments and keep-alives
            continue;
          }
          const data = JSON.parse(event.slice(6));
          if (typeof data.reg_no === "string") data.reg_no = maskId(data.reg_no, staff.role);
          controller.enqueue(encoder.encode(`data: ${JSON.stringify(data)}\n\n`));
        }
      },
    }),
  );
  return new Response(masked, {
    headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-cache, no-transform" },
  });
}
