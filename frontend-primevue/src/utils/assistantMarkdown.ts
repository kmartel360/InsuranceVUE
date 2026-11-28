/**
 * Lightweight, XSS-safe Markdown parser for Broker AI Assistant replies.
 *
 * Produces structured AST blocks and inline segments rendered strictly via
 * Vue template text interpolation (never `v-html`).
 */

export type InlineSegment =
  | { kind: "text"; text: string }
  | { kind: "strong"; text: string }
  | { kind: "code"; text: string }
  | { kind: "citation"; text: string };

export type MarkdownBlock =
  | { kind: "heading"; level: number; segments: InlineSegment[] }
  | { kind: "paragraph"; segments: InlineSegment[] }
  | { kind: "list"; ordered: boolean; items: InlineSegment[][] }
  | { kind: "codeblock"; text: string };

const INLINE_TOKEN_RE = /(\*\*[^*\n]+\*\*|`[^`\n]+`|\[[A-Za-z][A-Za-z0-9 &.-]{1,28},\s*p\.?\s*\d+(?:[\-–]\d+)?\])/g;

export function parseInlineSegments(line: string): InlineSegment[] {
  const segments: InlineSegment[] = [];
  let cursor = 0;

  for (const match of line.matchAll(INLINE_TOKEN_RE)) {
    const idx = match.index ?? 0;
    if (idx > cursor) {
      segments.push({ kind: "text", text: line.slice(cursor, idx) });
    }
    const token = match[0];
    if (token.startsWith("**") && token.endsWith("**")) {
      segments.push({ kind: "strong", text: token.slice(2, -2) });
    } else if (token.startsWith("`") && token.endsWith("`")) {
      segments.push({ kind: "code", text: token.slice(1, -1) });
    } else if (token.startsWith("[") && token.endsWith("]")) {
      segments.push({ kind: "citation", text: token.slice(1, -1) });
    } else {
      segments.push({ kind: "text", text: token });
    }
    cursor = idx + token.length;
  }

  if (cursor < line.length) {
    segments.push({ kind: "text", text: line.slice(cursor) });
  }
  return segments.length > 0 ? segments : [{ kind: "text", text: line }];
}

export function parseAssistantMarkdown(raw: string): MarkdownBlock[] {
  const lines = raw.replace(/\r\n/g, "\n").split("\n");
  const blocks: MarkdownBlock[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i] ?? "";
    const trimmed = line.trim();

    if (!trimmed) {
      i += 1;
      continue;
    }

    // Fenced code block
    if (trimmed.startsWith("```")) {
      const codeLines: string[] = [];
      i += 1;
      while (i < lines.length && !(lines[i] ?? "").trim().startsWith("```")) {
        codeLines.push(lines[i] ?? "");
        i += 1;
      }
      if (i < lines.length) i += 1;
      blocks.push({ kind: "codeblock", text: codeLines.join("\n") });
      continue;
    }

    // Heading
    const headingMatch = /^(#{1,4})\s+(.+)$/.exec(trimmed);
    if (headingMatch) {
      blocks.push({
        kind: "heading",
        level: headingMatch[1]?.length ?? 3,
        segments: parseInlineSegments(headingMatch[2] ?? ""),
      });
      i += 1;
      continue;
    }

    // Unordered list
    if (/^[-*•]\s+/.test(trimmed)) {
      const items: InlineSegment[][] = [];
      while (i < lines.length) {
        const cur = (lines[i] ?? "").trim();
        const m = /^[-*•]\s+(.+)$/.exec(cur);
        if (!m) break;
        items.push(parseInlineSegments(m[1] ?? ""));
        i += 1;
      }
      blocks.push({ kind: "list", ordered: false, items });
      continue;
    }

    // Ordered list
    if (/^\d+\.\s+/.test(trimmed)) {
      const items: InlineSegment[][] = [];
      while (i < lines.length) {
        const cur = (lines[i] ?? "").trim();
        const m = /^\d+\.\s+(.+)$/.exec(cur);
        if (!m) break;
        items.push(parseInlineSegments(m[1] ?? ""));
        i += 1;
      }
      blocks.push({ kind: "list", ordered: true, items });
      continue;
    }

    // Paragraph (join contiguous non-blank, non-block lines)
    const paraLines: string[] = [trimmed];
    i += 1;
    while (i < lines.length) {
      const next = (lines[i] ?? "").trim();
      if (
        !next ||
        next.startsWith("```") ||
        /^#{1,4}\s+/.test(next) ||
        /^[-*•]\s+/.test(next) ||
        /^\d+\.\s+/.test(next)
      ) {
        break;
      }
      paraLines.push(next);
      i += 1;
    }
    blocks.push({
      kind: "paragraph",
      segments: parseInlineSegments(paraLines.join(" ")),
    });
  }

  return blocks;
}
