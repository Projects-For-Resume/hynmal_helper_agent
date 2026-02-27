#!/usr/bin/env python3
"""Ingest row-level hymnal JSONL into a Chroma collection."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ingest Open Hymnal JSONL (id/document/metadata) into Chroma."
    )
    parser.add_argument(
        "--jsonl",
        default="open_hymnal_index_for_chroma.jsonl",
        help="Path to source JSONL file.",
    )
    parser.add_argument(
        "--persist-dir",
        default="./chroma_db_hymnal",
        help="Directory for persistent Chroma DB.",
    )
    parser.add_argument(
        "--collection",
        default="hymns",
        help="Chroma collection name.",
    )
    parser.add_argument(
        "--openai-model",
        default="text-embedding-3-small",
        help="OpenAI embedding model name.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=200,
        help="Batch size for collection.add().",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate JSONL format only (no Chroma writes).",
    )
    return parser.parse_args()


def load_rows(jsonl_path: Path) -> tuple[list[str], list[str], list[dict]]:
    ids: list[str] = []
    documents: list[str] = []
    metadatas: list[dict] = []

    with jsonl_path.open("r", encoding="utf-8") as f:
        for line_num, raw_line in enumerate(f, start=1):
            line = raw_line.strip()
            if not line:
                continue

            try:
                payload = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON at line {line_num}: {exc}") from exc

            row_id = payload.get("id")
            document = payload.get("document")
            metadata = payload.get("metadata")

            if not isinstance(row_id, str) or not row_id.strip():
                raise ValueError(f"Missing/invalid 'id' at line {line_num}")
            if not isinstance(document, str) or not document.strip():
                raise ValueError(f"Missing/invalid 'document' at line {line_num}")
            if not isinstance(metadata, dict):
                raise ValueError(f"Missing/invalid 'metadata' at line {line_num}")

            ids.append(row_id)
            documents.append(document)
            metadatas.append(_sanitize_metadata(metadata))

    if not ids:
        raise ValueError("No rows found in JSONL file.")

    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate IDs detected in JSONL.")

    return ids, documents, metadatas


def _sanitize_metadata(metadata: dict) -> dict:
    """Normalize metadata to Chroma-supported scalar values."""
    out: dict = {}
    for key, value in metadata.items():
        if value is None:
            continue
        if isinstance(value, list):
            if not value:
                continue
            out[key] = "; ".join(str(item) for item in value)
            continue
        out[key] = value
    return out


def ingest(
    ids: list[str],
    documents: list[str],
    metadatas: list[dict],
    persist_dir: str,
    collection_name: str,
    openai_model: str,
    batch_size: int,
) -> None:
    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("OPENAI_API_KEY is required for embedding generation.")

    # Keep Chroma/OpenAI auth variables aligned for local .env setups.
    chroma_key = os.getenv("CHROMA_OPENAI_API_KEY")
    if not chroma_key or chroma_key == "OPENAI_API_KEY":
        os.environ["CHROMA_OPENAI_API_KEY"] = os.environ["OPENAI_API_KEY"]

    import chromadb  # type: ignore[import-not-found]
    from chromadb.utils.embedding_functions import (  # type: ignore[import-not-found]
        OpenAIEmbeddingFunction,
    )

    client = chromadb.PersistentClient(path=persist_dir)
    embedding_function = OpenAIEmbeddingFunction(model_name=openai_model)

    collection = client.get_or_create_collection(
        name=collection_name,
        embedding_function=embedding_function,
    )

    total = len(ids)
    added = 0
    for start in range(0, total, batch_size):
        end = min(start + batch_size, total)
        collection.add(
            ids=ids[start:end],
            documents=documents[start:end],
            metadatas=metadatas[start:end],
        )
        added += end - start
        print(f"Added {added}/{total} rows")

    print(
        f"Finished ingest: {added} rows into collection '{collection_name}' "
        f"(persist dir: {persist_dir})"
    )


def main() -> None:
    # Load local .env so users can run without manual exports.
    try:
        from dotenv import load_dotenv  # type: ignore[import-not-found]
    except ImportError as exc:
        raise SystemExit(
            "python-dotenv is required. Install with: pip install python-dotenv"
        ) from exc

    load_dotenv()

    args = parse_args()
    jsonl_path = Path(args.jsonl).expanduser().resolve()
    if not jsonl_path.exists():
        raise SystemExit(f"JSONL file not found: {jsonl_path}")

    ids, documents, metadatas = load_rows(jsonl_path)
    print(f"Validated {len(ids)} rows from {jsonl_path}")

    if args.dry_run:
        print("Dry run complete (no Chroma writes).")
        return

    ingest(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        persist_dir=args.persist_dir,
        collection_name=args.collection,
        openai_model=args.openai_model,
        batch_size=args.batch_size,
    )


if __name__ == "__main__":
    main()
