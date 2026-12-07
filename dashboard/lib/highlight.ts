// Which lines of a cited document the answer most likely came from.
//
// The agent records which documents it cited, not which passage. So this is a
// heuristic: a line is highlighted when it contains a figure that also appears in
// the answer (184.6, 41.2, 52%). Good enough for numeric due-diligence answers;
// it highlights nothing when the answer has no figures. Unit-tested in highlight.test.ts.

/** Numbers in a text, normalised: "EUR 184.6m" -> "184.6", "1,250" -> "1250".
 *  Citation ids (DR-007, DR-007#12) and single digits are left out: they match too much. */
export function figuresIn(text: string): Set<string> {
  const withoutIds = text.replace(/DR-\d+(?:#\w+)?/g, "");
  const matches = withoutIds.match(/\d[\d,]*(?:\.\d+)?/g) ?? [];
  return new Set(matches.map((m) => m.replace(/,/g, "")).filter((m) => m.length > 1));
}

/** Indexes of the document lines that share a figure with the answer. Years are ignored,
 *  because "FY2025" appears on almost every line of a financial document. */
export function highlightedLines(content: string, answer: string): Set<number> {
  const wanted = [...figuresIn(answer)].filter((f) => !isYear(f));
  const lines = content.split("\n");
  const hits = new Set<number>();
  lines.forEach((line, index) => {
    const present = figuresIn(line);
    if (wanted.some((f) => present.has(f))) hits.add(index);
  });
  return hits;
}

function isYear(figure: string): boolean {
  return /^(19|20)\d\d$/.test(figure);
}
