// Reads a tape file's VIN and amount columns (SPEC_DECISIONS 123, 124). Columns are found by their
// header, since header names differ between lenders' files; quoted fields with commas are handled.
// Used only to type values a person would paste and to scan for values that must not appear.
import { readFileSync } from "node:fs";

/** A VIN: 17 characters of [A-HJ-NPR-Z0-9] (SPEC 9). */
export const VIN_PATTERN = /[A-HJ-NPR-Z0-9]{17}/;

/**
 * The VIN pattern as a token of its own, not inside a longer run of letters and digits. Every
 * 64-character hex hash holds digit runs, and the genesis hash is all zeros, so the bare pattern
 * would match inside hashes; a VIN in text stands alone (SPEC_DECISIONS 123).
 */
export const VIN_TOKEN = /(?<![A-Za-z0-9])[A-HJ-NPR-Z0-9]{17}(?![A-Za-z0-9])/;

function parseLine(line: string): string[] {
  const cells: string[] = [];
  let cell = "";
  let quoted = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i]!;
    if (quoted) {
      if (ch === '"' && line[i + 1] === '"') {
        cell += '"';
        i += 1;
      } else if (ch === '"') quoted = false;
      else cell += ch;
    } else if (ch === '"') quoted = true;
    else if (ch === ",") {
      cells.push(cell);
      cell = "";
    } else cell += ch;
  }
  cells.push(cell);
  return cells;
}

function table(file: string): { header: string[]; rows: string[][] } {
  const lines = readFileSync(file, "utf-8")
    .replace(/^﻿/, "")
    .split(/\r?\n/)
    .filter((l) => l.trim() !== "");
  return { header: parseLine(lines[0]!).map((h) => h.trim()), rows: lines.slice(1).map(parseLine) };
}

function columns(header: string[], test: RegExp): number[] {
  return header.flatMap((h, i) => (test.test(h) ? [i] : []));
}

/** Every distinct value of the tape's VIN column, as written in the file, in file order. */
export function tapeVins(file: string): string[] {
  const { header, rows } = table(file);
  const [index] = columns(header, /^vin$/i);
  if (index === undefined) throw new Error(`no VIN column in ${file}`);
  const vins = rows.map((r) => (r[index] ?? "").trim()).filter((v) => v !== "");
  return [...new Set(vins)];
}

/** The tape's amounts in the decimal forms a page could show: 44230.36 and 44,230.36. */
export function tapeAmounts(file: string): string[] {
  const { header, rows } = table(file);
  const indexes = columns(header, /amt|amount|bal/i);
  if (indexes.length === 0) throw new Error(`no amount column in ${file}`);
  const out = new Set<string>();
  for (const row of rows) {
    for (const i of indexes) {
      const plain = (row[i] ?? "").replace(/[$,\s]/g, "");
      if (!/^\d+\.\d{2}$/.test(plain)) continue;
      const [whole, cents] = plain.split(".") as [string, string];
      out.add(plain);
      out.add(`${whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",")}.${cents}`);
    }
  }
  return [...out];
}
