#
# pip install chromadb openai langchain-text-splitters fire python-dotenv
#
from functools import wraps
from pathlib import Path
from typing import Iterable, Any
from datetime import datetime

import chromadb
from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction
from langchain_text_splitters import RecursiveCharacterTextSplitter

TEXT_EXTS = {
    ".txt", ".md", ".rst",
    ".py", ".js", ".ts", ".java", ".go", ".rs",
    ".html", ".css", ".json", ".yaml", ".yml",
    ".toml", ".ini", ".cfg",
}

FINDINGS_PATH = Path("findings.md")


def iter_files(root: Path) -> Iterable[Path]:
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in TEXT_EXTS:
            yield p


def read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return p.read_text(encoding="utf-8", errors="ignore")


def ingest_folder(
    persist_dir: str,            # path to chromaDB dir
    chroma_collection_name: str, # which collection to ingest to
    folder: str,                 # folder to ingest
    openai_model: str = "text-embedding-3-small",
    chunk_size: int = 1200,
    chunk_overlap: int = 150,
    batch_size: int = 256,
) -> None:
    root = Path(folder).expanduser().resolve()
    if not root.is_dir():
        raise SystemExit(f"Not a directory: {root}")

    # Persistent DB
    client = chromadb.PersistentClient(path=persist_dir)

    # OpenAI embeddings (uses OPENAI_API_KEY env var by default)
    openai_ef = OpenAIEmbeddingFunction(model_name=openai_model)

    collection = client.get_or_create_collection(
        name=chroma_collection_name,
        embedding_function=openai_ef,
    )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        is_separator_regex=False,
    )

    ids: list[str] = []
    docs: list[str] = []
    metas: list[dict[str, Any]] = []

    added = 0

    for file_path in iter_files(root):
        text = read_text(file_path)
        if not text.strip():
            continue

        rel_path = str(file_path.relative_to(root))
        collection_id = file_path.parent.name  # containing folder name

        chunks = splitter.split_text(text)

        for i, chunk in enumerate(chunks):
            chunk_id = f"{rel_path}::chunk_{i}"  # unique per file+chunk
            ids.append(chunk_id)
            docs.append(chunk)
            metas.append(
                {
                    "filename": file_path.name,
                    "chunk_index": i,
                    "collection_id": collection_id,
                    "rel_path": rel_path,
                }
            )

        if len(ids) >= batch_size:
            collection.add(ids=ids, documents=docs, metadatas=metas)
            added += len(ids)
            ids, docs, metas = [], [], []

    if ids:
        collection.add(ids=ids, documents=docs, metadatas=metas)
        added += len(ids)

    print(
        f"Ingested {added} chunks into '{chroma_collection_name}' "
        f"(persisted at '{persist_dir}')."
    )


def _get_whole_documents(
    collection,
    filenames: list[str],
) -> list[str]:
    whole_docs = []
    for filename in set(filenames):
        got = collection.get(
            where={"filename": filename},
            include=["documents", "metadatas"],
        )
        pairs = list(zip(got["documents"], got["metadatas"]))
        pairs.sort(key=lambda x: x[1]["chunk_index"])
        full_text = "".join(t for t, _ in pairs)
        whole_docs.append(full_text)
    return whole_docs


def query_whole_documents(
    chroma_dir: str,
    collection: str,
    query: str,
    n_results: int = 5,
) -> list[str]:
    client = chromadb.PersistentClient(path=chroma_dir)
    collection = client.get_collection(name=collection)

    # 1) Find best matching chunks (we only need metadata here)
    q = collection.query(
        query_texts=[query],
        n_results=n_results,
        include=["metadatas"],
    )

    # 2) Fetch and stitch all chunks for those filenames
    filenames = [meta["filename"] for meta in q["metadatas"][0]]
    docs = _get_whole_documents(collection, filenames)

    return docs


def _append_to_findings(header: str, body: str) -> None:
    """Append a section to findings.md with a header and body in Markdown."""
    timestamp = datetime.now().isoformat(timespec="seconds")
    with FINDINGS_PATH.open("a", encoding="utf-8") as f:
        f.write(f"\n\n## {header} ({timestamp})\n\n")
        f.write(body)
        f.write("\n")


@wraps(query_whole_documents)
def cli_query(
    chroma_dir: str,
    collection: str,
    query: str,
    n_results: int = 5,
    max_chars: int = 300,
):
    """
    Whole-document preview + reflection.

    - Retrieves the best-matching talks.
    - Shows a preview of each (truncated to max_chars).
    - Prompts you for your findings.
    - Appends everything to findings.md.
    """
    # 1) Run the retrieval
    docs = query_whole_documents(
        chroma_dir=chroma_dir,
        collection=collection,
        query=query,
        n_results=n_results,
    )

    # 2) Build a preview string for the terminal
    preview = "\n\n".join(doc[:max_chars] for doc in docs)
    print("\n=== Top matches (preview) ===\n")
    print(preview)

    # 3) Prompt for multi-line findings (empty line ends input)
    print("\n=== Your findings ===")
    print("Type your thoughts, then press ENTER on an empty line to finish:")

    lines = []
    while True:
        line = input()
        if line.strip() == "":
            break
        lines.append(line)

    reflection = "\n".join(lines)

    # 4) Build markdown body and append to findings.md
    body_parts = [
        f"**Query:** {query}\n",
        f"\n**Preview of results** (first {max_chars} characters of each):\n\n",
        "```text\n",
        preview,
        "\n```\n\n",
        "**Your findings:**\n\n",
        reflection,
        "\n",
    ]
    _append_to_findings(header=f"Query: {query}", body="".join(body_parts))

    # 5) Also return the preview string as CLI output
    return preview


def cli_query_snippet(
    chroma_dir: str,
    collection: str,
    query: str,
    n_results: int = 5,
):
    """
    Show the most relevant chunks/snippets directly from Chroma
    and record your reflections in findings.md.
    """
    client = chromadb.PersistentClient(path=chroma_dir)
    col = client.get_collection(name=collection)

    result = col.query(
        query_texts=[query],
        n_results=n_results,
        include=["documents", "metadatas"],
    )

    chunks = result["documents"][0]

    print("\n=== Most relevant chunks ===\n")
    for i, chunk in enumerate(chunks, start=1):
        print(f"[{i}] {chunk}\n")

    # Prompt for multi-line findings (empty line ends input)
    print("\n=== Your findings about these snippets ===")
    print("Type your thoughts, then press ENTER on an empty line to finish:")

    lines = []
    while True:
        line = input()
        if line.strip() == "":
            break
        lines.append(line)

    reflection = "\n".join(lines)

    # Build markdown body and append to findings.md
    body_parts = [
        f"**Query (snippet mode):** {query}\n",
        "\n**Top snippets:**\n\n",
        "```text\n",
        "\n\n".join(chunks),
        "\n```\n\n",
        "**Your findings:**\n\n",
        reflection,
        "\n",
    ]
    _append_to_findings(header=f"Snippet query: {query}", body="".join(body_parts))

    return chunks

def get_snippets(
    chroma_dir: str,
    collection: str,
    query: str,
    n_results: int = 5,
) -> list[str]:
    """Programmatic helper: return top chunks for a query."""
    client = chromadb.PersistentClient(path=chroma_dir)
    col = client.get_collection(name=collection)

    result = col.query(
        query_texts=[query],
        n_results=n_results,
        include=["documents"],
    )
    return result["documents"][0]


if __name__ == "__main__":
    import fire
    from dotenv import load_dotenv

    load_dotenv()

    fire.Fire(
        {
            "ingest": ingest_folder,
            "query": cli_query,           # whole docs + findings.md
            "snippet": cli_query_snippet, # short relevant chunks + findings.md
        }
    )
