#!/usr/bin/env python3
"""Convert Open Hymnal CSV into row-level JSONL for Chroma ingestion."""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path


def clean(value: str | None) -> str:
    """Normalize whitespace and trim."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", value).strip()


def split_aliases(raw_aliases: str) -> list[str]:
    if not raw_aliases.strip():
        return []
    return [a.strip() for a in raw_aliases.split(";") if a.strip()]


def slugify(value: str) -> str:
    lowered = value.lower().strip()
    lowered = re.sub(r"[^a-z0-9]+", "-", lowered)
    lowered = re.sub(r"-{2,}", "-", lowered)
    return lowered.strip("-") or "untitled"


def build_document(row: dict[str, str], aliases: list[str]) -> str:
    parts: list[str] = []
    parts.append(f"Title: {row['Title']}.")
    parts.append(f"Hymn number: {row['No']}.")
    parts.append(f"Section: {row['Section']}.")
    if row["Complexity"]:
        parts.append(f"Complexity: {row['Complexity']}.")
    if row["Author_Translator"]:
        parts.append(f"Author/Translator: {row['Author_Translator']}.")
    if row["Tune"]:
        parts.append(f"Tune: {row['Tune']}.")
    if row["Composer_Arranger"]:
        parts.append(f"Composer/Arranger: {row['Composer_Arranger']}.")
    if aliases:
        parts.append(f"Aliases: {'; '.join(aliases)}.")
    else:
        parts.append("Aliases: none.")
    return " ".join(parts)


def convert(csv_path: Path, output_path: Path) -> int:
    rows_written = 0
    with csv_path.open("r", encoding="utf-8", newline="") as in_file, output_path.open(
        "w", encoding="utf-8"
    ) as out_file:
        reader = csv.DictReader(in_file)

        for index, raw_row in enumerate(reader, start=1):
            title = clean(raw_row.get("Title"))
            number = clean(raw_row.get("No"))
            section = clean(raw_row.get("Section"))

            # Skip empty trailing rows.
            if not (title or number or section):
                continue

            row = {
                "Title": title,
                "No": number,
                "Section": section,
                "Complexity": clean(raw_row.get("Complexity")),
                "Author_Translator": clean(raw_row.get("Author_Translator")),
                "Tune": clean(raw_row.get("Tune")),
                "Composer_Arranger": clean(raw_row.get("Composer_Arranger")),
                "Aliases": clean(raw_row.get("Aliases")),
            }
            aliases = split_aliases(row["Aliases"])

            try:
                complexity_num = int(row["Complexity"]) if row["Complexity"] else None
            except ValueError:
                complexity_num = None

            hymn_id = f"hymn-{row['No']}" if row["No"] else f"title-{slugify(title)}-{index}"
            metadata = {
                "id": hymn_id,
                "title": row["Title"],
                "no": row["No"],
                "section": row["Section"],
                "section_normalized": row["Section"].lower(),
                "complexity": complexity_num if complexity_num is not None else row["Complexity"],
                "author_translator": row["Author_Translator"],
                "tune": row["Tune"],
                "composer_arranger": row["Composer_Arranger"],
                "aliases": aliases,
                "aliases_count": len(aliases),
            }

            payload = {
                "id": hymn_id,
                "document": build_document(row, aliases),
                "metadata": metadata,
            }
            out_file.write(json.dumps(payload, ensure_ascii=True) + "\n")
            rows_written += 1

    return rows_written


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert Open Hymnal CSV to row-level JSONL for Chroma ingestion."
    )
    parser.add_argument(
        "--csv",
        default="open_hymnal_index_with_aliases.csv",
        help="Path to source CSV file.",
    )
    parser.add_argument(
        "--out",
        default="open_hymnal_index_for_chroma.jsonl",
        help="Path to output JSONL file.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    csv_path = Path(args.csv).expanduser().resolve()
    out_path = Path(args.out).expanduser().resolve()

    if not csv_path.exists():
        raise SystemExit(f"CSV file not found: {csv_path}")

    rows_written = convert(csv_path, out_path)
    print(f"Wrote {rows_written} JSONL rows to {out_path}")


if __name__ == "__main__":
    main()
