// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Parse cells copied from Excel / LibreOffice / Google Sheets.
// They arrive as TSV text: tabs between cells, new lines between rows, and
// cells with tabs/new lines inside are wrapped in "double quotes".

export type Row = Record<string, string>;

export function parseTsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') {
        cell += '"'; // "" inside quotes = one quote
        i++;
      } else if (c === '"') {
        quoted = false;
      } else {
        cell += c;
      }
    } else if (c === '"' && cell === "") {
      quoted = true;
    } else if (c === "\t") {
      row.push(cell);
      cell = "";
    } else if (c === "\n" || c === "\r") {
      if (c === "\r" && text[i + 1] === "\n") i++;
      row.push(cell);
      rows.push(row);
      row = [];
      cell = "";
    } else {
      cell += c;
    }
  }
  if (cell !== "" || row.length) {
    row.push(cell);
    rows.push(row);
  }
  return rows.filter((r) => r.some((v) => v.trim() !== "")); // skip empty rows
}

/** First row = header (same rules as tables.py: unique, never empty). */
export function rowsFromMatrix(matrix: string[][]): Row[] {
  if (matrix.length === 0) return [];
  const headers: string[] = [];
  matrix[0].forEach((raw, index) => {
    const base = raw.trim() || `column_${index + 1}`;
    let name = base;
    for (let n = 2; headers.includes(name); n++) name = `${base}_${n}`;
    headers.push(name);
  });
  return matrix
    .slice(1)
    .map((cells) => Object.fromEntries(headers.map((h, i) => [h, (cells[i] ?? "").trim()])));
}

/** Does this pasted text look like spreadsheet cells (at least a header + one row)? */
export function looksLikeTable(text: string): boolean {
  return text.includes("\t") && /\r?\n./.test(text.trim());
}
