// On-screen cards for spoken answers (brief: every spoken answer also renders a card).
// Built with DOM APIs and textContent only: card data never becomes HTML.

export type CardRow = {
  code: string;
  title: string;
  attended: number;
  held: number;
  percent: number | null;
  status: "ok" | "warn" | "low" | "none";
  hint: string;
};

export type Card =
  | {
      kind: "attendance";
      title: string;
      summary: string;
      rows: CardRow[];
      highlight: string | null;
      link?: { href: string; label: string };
    }
  | {
      kind: "list";
      title: string;
      summary: string;
      items: ListItem[];
      link?: { href: string; label: string };
    }
  | { kind: "message"; title: string; body: string; link?: { href: string; label: string } }
  | { kind: "navigate"; title: string; body: string; href: string }
  | {
      kind: "confirm";
      title: string;
      rows: { label: string; value: string }[];
      note: string;
      actions: { label: string; say: string }[];
    };

/** How long the spoken "Opening …" gets before the page changes. */
export const NAVIGATE_DELAY_MS = 1200;

export type ListItem = {
  label: string;
  value: string;
  note: string;
  status: "ok" | "warn" | "low" | "none";
};

function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  className?: string,
  text?: string,
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

/** Links stay on the host site: only same-origin relative paths are followed. */
function safeHref(href: string): string | null {
  return /^\/(?![/\\])/.test(href) ? href : null;
}

/**
 * `onSay` sends a reply as if the student had said it (the confirm card's buttons).
 * The card never writes anything itself: "yes" goes back through the same turn as speech.
 */
export function renderCard(card: Card, onSay?: (text: string) => void): HTMLElement {
  const box = el("section", "card");
  box.setAttribute("aria-label", card.title);
  box.append(el("h3", undefined, card.title));
  if (card.kind === "attendance") {
    box.append(el("p", undefined, card.summary));
    const list = el("ul");
    for (const row of card.rows) {
      const item = el("li", row.code === card.highlight ? "hl" : undefined);
      item.append(
        el("span", "code", row.code),
        el("span", "pct " + row.status, row.percent === null ? "–" : `${row.percent}%`),
        el("span", "name", row.title),
        el("span", "hint", `${row.attended}/${row.held} attended · ${row.hint}`),
      );
      list.append(item);
    }
    box.append(list);
  } else if (card.kind === "list") {
    box.append(el("p", undefined, card.summary));
    if (card.items.length > 0) {
      const list = el("ul", "items");
      for (const item of card.items) {
        const li = el("li");
        li.append(
          el("span", "code", item.label),
          el("span", "pct " + item.status, item.value),
          el("span", "hint", item.note),
        );
        list.append(li);
      }
      box.append(list);
    }
  } else if (card.kind === "confirm") {
    const list = el("dl", "fields");
    for (const row of card.rows) {
      list.append(el("dt", undefined, row.label), el("dd", undefined, row.value));
    }
    box.append(list, el("p", "small", card.note));
    const buttons = el("div", "actions");
    for (const action of card.actions) {
      const b = el("button", action.say === "yes" ? "primary" : undefined, action.label);
      b.type = "button";
      b.addEventListener("click", () => {
        buttons.querySelectorAll("button").forEach((x) => (x.disabled = true)); // answer once
        onSay?.(action.say);
      });
      buttons.append(b);
    }
    box.append(buttons);
  } else if (card.kind === "navigate") {
    box.append(el("p", undefined, card.body));
    const href = safeHref(card.href);
    if (href) {
      const a = el("a", undefined, `Opening ${card.title}…`);
      a.href = href;
      box.append(a);
      // Only same-origin paths are ever followed (safeHref); the card stays as a fallback link.
      window.setTimeout(() => window.location.assign(href), NAVIGATE_DELAY_MS);
    }
  } else {
    box.append(el("p", undefined, card.body));
  }
  const link = "link" in card ? card.link : undefined;
  const href = link ? safeHref(link.href) : null;
  if (link && href) {
    const a = el("a", undefined, link.label);
    a.href = href;
    box.append(a);
  }
  return box;
}
