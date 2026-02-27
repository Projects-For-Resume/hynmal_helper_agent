import re
import csv
import pdfplumber
from dataclasses import dataclass

PDF_PATH = "Solace AI Agent Case Study_Open Hymnal.pdf"
CSV_PATH = "open_hymnal_index_with_aliases.csv"

INDEX_START_MARKER = "Title No. Section"
INDEX_END_MARKER = "OPENING SONGS"

@dataclass
class HymnRow:
    Title: str
    No: str | None
    Section: str | None
    Complexity: str | None
    Author_Translator: str | None
    Tune: str | None
    Composer_Arranger: str | None


def parse_alias_mapping(title: str) -> tuple[str, str] | None:
    """Return (alias, canonical_title) for 'alias see canonical' rows."""
    s = (title or "").strip()
    if " see " not in s:
        return None
    alias, target = s.split(" see ", 1)
    alias = alias.strip()
    target = target.strip()
    if not alias or not target:
        return None
    return alias, target


def build_alias_lookup(rows: list[HymnRow]) -> dict[str, list[str]]:
    """Map canonical titles to all aliases discovered in cross-reference rows."""
    canonical_to_aliases: dict[str, list[str]] = {}
    for row in rows:
        # Alias rows are emitted as cross references with no hymn number.
        if row.No:
            continue
        mapping = parse_alias_mapping(row.Title)
        if not mapping:
            continue
        alias, canonical = mapping
        canonical_to_aliases.setdefault(canonical, []).append(alias)
    return canonical_to_aliases

def parse_cross_reference(line: str) -> HymnRow:
    return HymnRow(
        Title=line.strip(),
        No=None,
        Section=None,
        Complexity=None,
        Author_Translator=None,
        Tune=None,
        Composer_Arranger=None,
    )

def normalize_cell(value: object) -> str | None:
    if value is None:
        return None
    normalized = re.sub(r"\s+", " ", str(value)).strip()
    return normalized or None


def is_index_header_row(title: str | None, no: str | None, section: str | None) -> bool:
    return (
        (title or "").strip().lower() == "title"
        and (no or "").strip().lower() in {"no.", "no"}
        and (section or "").strip().lower() == "section"
    )


def extract_rows_from_index_tables() -> list[HymnRow]:
    rows: list[HymnRow] = []

    with pdfplumber.open(PDF_PATH) as pdf:
        for page in pdf.pages:
            table = page.extract_table()
            if not table:
                continue

            for raw_row in table:
                if not raw_row:
                    continue

                # Expected index schema has 7 columns. Ignore malformed rows.
                padded = (list(raw_row) + [None] * 7)[:7]
                title, no, section, complexity, author, tune, composer = [
                    normalize_cell(cell) for cell in padded
                ]

                if not title:
                    continue
                if is_index_header_row(title, no, section):
                    continue

                if not no and parse_alias_mapping(title):
                    rows.append(parse_cross_reference(title))
                    continue

                rows.append(
                    HymnRow(
                        Title=title,
                        No=no,
                        Section=section,
                        Complexity=complexity,
                        Author_Translator=author,
                        Tune=tune,
                        Composer_Arranger=composer,
                    )
                )

    if not rows:
        raise RuntimeError("Could not extract index table rows from PDF")

    return rows

def main():
    rows = extract_rows_from_index_tables()

    # Build alias lookup from cross-reference rows.
    canonical_to_aliases = build_alias_lookup(rows)

    # Write a single final CSV (canonical hymn rows + Aliases column).
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "Title",
            "No",
            "Section",
            "Complexity",
            "Author_Translator",
            "Tune",
            "Composer_Arranger",
            "Aliases",
        ])
        for r in rows:
            # Skip alias-only rows like "Foo see Bar"; aliases are folded into
            # canonical rows via the Aliases column.
            if not r.No and parse_alias_mapping(r.Title):
                continue
            w.writerow([
                r.Title,
                r.No or "",
                r.Section or "",
                r.Complexity or "",
                r.Author_Translator or "",
                r.Tune or "",
                r.Composer_Arranger or "",
                "; ".join(canonical_to_aliases.get(r.Title, [])),
            ])

    print(f"Wrote {len(rows)} rows to {CSV_PATH}")

if __name__ == "__main__":
    main()
