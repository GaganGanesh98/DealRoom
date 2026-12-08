// Which lines of a cited document to highlight in the source preview.
//
// Answers cite passages ("DR-012#2"), so passageLines() can mark exactly the cited
// passage. Older answers cite only the document ("DR-012"); for those, highlightedLines()
// falls back to a heuristic: a line containing a figure that also appears in the answer.
// Unit-tested in highlight.test.ts.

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

/** Indexes of the document lines that belong to a passage. A passage is whole paragraphs
 *  of the document, so every non-empty line of it appears in the passage text. */
export function passageLines(content: string, passage: string): Set<number> {
  const hits = new Set<number>();
  content.split("\n").forEach((line, index) => {
    if (line.trim() && passage.includes(line.trim())) hits.add(index);
  });
  return hits;
}
