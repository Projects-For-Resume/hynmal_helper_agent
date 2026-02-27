#
# pip install gradio openai python-dotenv
#
from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
from time import time
from typing import Any, Dict, List, cast

import chromadb
import gradio as gr
from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction
from dotenv import load_dotenv
from openai import Client

from chroma_demo import get_snippets
from usage import format_usage_markdown, print_usage


# ----------------- Configuration -----------------

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent

ROLE_PATH = BASE_DIR / "role.md"
PROMPT_PATH = BASE_DIR / "prompt.md"
LOG_DIR = BASE_DIR / "log conversations"

CHROMA_DIR = str((ROOT_DIR / "chroma_db_hymnal").resolve())
CHROMA_COLLECTION = "hymns"
CHROMA_JSONL_PATH = ROOT_DIR / "open_hymnal_index_for_chroma.jsonl"
MODEL_NAME = "gpt-5-nano"
SNIPPET_COUNT = 5
EMBED_MODEL = "text-embedding-3-small"

load_dotenv(ROOT_DIR / ".env")
load_dotenv()
if not os.getenv("CHROMA_OPENAI_API_KEY") and os.getenv("OPENAI_API_KEY"):
    os.environ["CHROMA_OPENAI_API_KEY"] = os.environ["OPENAI_API_KEY"]
client = Client()

# One active log file per Gradio session.
SESSION_LOG_FILES: dict[str, Path] = {}
COLLECTION_READY = False


# ----------------- Prompt / Role helpers -----------------

def read_markdown_file(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8").strip()


def build_prompt_prefix() -> str:
    role_text = read_markdown_file(ROLE_PATH)
    prompt_text = read_markdown_file(PROMPT_PATH)

    blocks: list[str] = []
    if role_text:
        blocks.append(role_text)
    if prompt_text:
        blocks.append(prompt_text)
    return "\n\n".join(blocks).strip()


# ----------------- Logging helpers -----------------

def _timestamp_slug() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _session_key(request: gr.Request | None) -> str:
    if request is None:
        return "local"
    session_hash = getattr(request, "session_hash", None)
    return session_hash or "local"


def _new_log_path() -> Path:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    base = _timestamp_slug()
    candidate = LOG_DIR / f"{base}.md"
    count = 1
    while candidate.exists():
        candidate = LOG_DIR / f"{base}_{count}.md"
        count += 1
    return candidate


def _get_conversation_log_path(history: List[Dict], request: gr.Request | None) -> Path:
    key = _session_key(request)
    should_start_new = len(history) == 0 or key not in SESSION_LOG_FILES
    if should_start_new:
        log_path = _new_log_path()
        SESSION_LOG_FILES[key] = log_path
        with log_path.open("w", encoding="utf-8") as f:
            f.write("# Conversation Log\n\n")
            f.write(f"Started: {datetime.now().isoformat(timespec='seconds')}\n")
    return SESSION_LOG_FILES[key]


def append_conversation_markdown(
    log_path: Path,
    user_message: str,
    assistant_message: str,
    snippets: List[str],
    usage_markdown: str,
    total_latency_seconds: float,
    time_to_first_token_seconds: float | None,
) -> None:
    with log_path.open("a", encoding="utf-8") as f:
        f.write("\n\n---\n\n")
        f.write("## Turn\n\n")
        f.write("**User:**\n\n")
        f.write(user_message)
        f.write("\n\n**Assistant:**\n\n")
        f.write(assistant_message)

        if snippets:
            f.write("\n\n**Retrieved snippets:**\n\n```text\n")
            f.write("\n\n".join(snippets))
            f.write("\n```\n")

        if usage_markdown:
            f.write("\n\n**Usage:**\n\n")
            f.write(usage_markdown)
            f.write("\n")

        f.write("\n\n**Latency:**\n\n")
        f.write(f"- Total response time: {total_latency_seconds:.2f}s\n")
        if time_to_first_token_seconds is not None:
            f.write(f"- Time to first token: {time_to_first_token_seconds:.2f}s\n")
        else:
            f.write("- Time to first token: unavailable (no streamed text delta received)\n")


# ----------------- Chat / RAG logic -----------------


def _sanitize_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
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


def ensure_hymns_collection() -> None:
    global COLLECTION_READY
    if COLLECTION_READY:
        return

    client_db = chromadb.PersistentClient(path=CHROMA_DIR)
    try:
        existing = client_db.get_collection(name=CHROMA_COLLECTION)
        if existing.count() > 0:
            COLLECTION_READY = True
            return
    except Exception:
        pass

    if not CHROMA_JSONL_PATH.exists():
        raise RuntimeError(f"Missing JSONL source file: {CHROMA_JSONL_PATH}")

    collection = client_db.get_or_create_collection(
        name=CHROMA_COLLECTION,
        embedding_function=OpenAIEmbeddingFunction(model_name=EMBED_MODEL),
    )
    if collection.count() > 0:
        COLLECTION_READY = True
        return

    ids: list[str] = []
    docs: list[str] = []
    metas: list[dict[str, Any]] = []
    batch_size = 200

    with CHROMA_JSONL_PATH.open("r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line:
                continue
            row = json.loads(line)
            ids.append(str(row["id"]))
            docs.append(str(row["document"]))
            metas.append(_sanitize_metadata(dict(row["metadata"])))
            if len(ids) >= batch_size:
                collection.add(ids=ids, documents=docs, metadatas=metas)
                ids, docs, metas = [], [], []

    if ids:
        collection.add(ids=ids, documents=docs, metadatas=metas)

    COLLECTION_READY = True

def answer_question(message: str, history: List[Dict], request: gr.Request):
    ensure_hymns_collection()
    snippets = get_snippets(
        chroma_dir=CHROMA_DIR,
        collection=CHROMA_COLLECTION,
        query=message,
        n_results=SNIPPET_COUNT,
    )
    context_text = "\n\n".join(snippets)

    prompt_prefix = build_prompt_prefix()
    prompt = (
        f"{prompt_prefix}\n\n"
        f"User question:\n{message}\n\n"
        f"Relevant hymnal excerpts:\n\n{context_text}"
    ).strip()

    start = time()
    answer = ""
    resp = None
    first_token_at: float | None = None

    with client.responses.stream(model=MODEL_NAME, input=prompt) as stream:
        for event in stream:
            if event.type == "response.output_text.delta":
                if first_token_at is None:
                    first_token_at = time()
                answer += event.delta
                yield answer
        resp = stream.get_final_response()

    elapsed = round(time() - start, 2)

    if not answer:
        answer = getattr(resp, "output_text", "") or ""
    if not answer:
        try:
            output = cast(Any, resp).output
            first = output[0] if output else None
            content = getattr(first, "content", None)
            if content:
                answer = getattr(content[0], "text", "") or ""
        except Exception:
            answer = ""

    print(f"Took {elapsed} seconds\n")
    if resp is not None and getattr(resp, "usage", None) is not None:
        print_usage(MODEL_NAME, resp.usage)
        usage_md = format_usage_markdown(MODEL_NAME, [resp.usage])
    else:
        usage_md = ""
    log_path = _get_conversation_log_path(history=history, request=request)
    append_conversation_markdown(
        log_path=log_path,
        user_message=message,
        assistant_message=answer,
        snippets=snippets,
        usage_markdown=usage_md,
        total_latency_seconds=elapsed,
        time_to_first_token_seconds=(
            round(first_token_at - start, 2) if first_token_at is not None else None
        ),
    )

    if not answer:
        yield "I could not generate a response. Please try again."


# ----------------- Gradio app -----------------

demo = gr.ChatInterface(
    fn=answer_question,
    title="Hymnal Helper",
    description=(
        "Ask for hymn recommendations and details grounded in the Open Hymnal Chroma collection."
    ),
)


def main() -> None:
    demo.launch(share=True)


if __name__ == "__main__":
    main()
