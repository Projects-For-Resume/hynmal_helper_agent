# Review: Task Outline + Open Hymnal Case Study + Template Agent

## 1. What you have

### Task Assignment Outline (Scott’s ask)
- **Goal:** Proof-of-concept Solace AI agent that helps a pastor **pick a hymn for Lent**.
- **Source:** Open Hymnal PDF (~390 pages, public domain), organized by liturgical season, with **Lent-tagged hymns** and metadata (composer, era, lyrics).
- **Constraints:** Whatever gets you there fastest; something a real pastor can “get” and use for actionable feedback.
- **Deadline:** Prototype link by EOD Monday 3/2; follow-up call Friday 3/6.
- **Success:** Does it work (even barely)? Can a non-technical pastor interact with it? Smart tradeoffs vs perfection.

### Open Hymnal (case study PDF)
- **File:** `Solace AI Agent Case Study_Open Hymnal.pdf` in project root (~7.9 MB).
- **Content:** Hymns by liturgical season, Lent tagging, metadata (composer, era), full lyrics.
- **Implication for RAG:** We need to get this PDF into a retrievable form (text/chunks) and optionally preserve structure (season, Lent, composer, era) for better retrieval and answers.

### Template Agent Folder (what’s built)
| Piece | Role |
|-------|------|
| **chroma_demo.py** | RAG pipeline: ingest folder → ChromaDB, query/snippet retrieval, `get_snippets()` for the bot |
| **gospel_bot.py** | Gradio chat: uses `get_snippets()` + OpenAI Responses API, logs to `conversation.md` |
| **usage.py** | Token/cost reporting |
| **October_2025/** | Ingested General Conference talks (text files) |
| **chroma_db/** | Persisted Chroma DB, collection `"talks"` |

**Important:** The template only ingests **text files** (`.txt`, `.md`, etc.). It does **not** read PDFs. So the Open Hymnal PDF cannot be used as-is with the current pipeline.

### Actual Agent Folder
- Empty. Intended as the place to build the Lent hymn-picker (or a copy of the template adapted for the hymnal).

---

## 2. RAG problem in one sentence

**The template expects a folder of text files; your source is a single PDF.** To “get this ready to go,” we need: **PDF → text (and optionally structure) → Chroma (new collection) → bot that uses that collection.**

---

## 3. RAG readiness plan

### Option A: PDF → text folder → existing pipeline (fastest)
1. **Extract text from the PDF** (e.g. `pypdf`, `pymupdf`, or `pdfplumber`).
2. **Write one or more `.txt` files** into a folder (e.g. `Actual Agent Folder/hymnal_text/`), optionally one file per section or per hymn if you can detect structure.
3. **Ingest that folder** with the existing `chroma_demo.ingest_folder()` into a **new** Chroma collection (e.g. `"hymns"` or `"open_hymnal"`) and a **new** DB path (e.g. `./chroma_db_hymnal`) so it doesn’t mix with `"talks"`.
4. **Clone/adapt the bot** (in Actual Agent Folder): point it at `chroma_db_hymnal` and collection `"hymns"`, and change the system prompt to “help pastor pick a hymn for Lent” using only the provided hymnal excerpts.

**Pros:** Reuses all existing ingest and retrieval code. **Cons:** You may split hymns across chunks; no metadata filtering (e.g. “only Lent”) unless you add it later.

### Option B: Add PDF support to the pipeline (more flexible)
1. **Add a PDF loader** in `chroma_demo.py` (or a separate `ingest_pdf` path): open the Open Hymnal PDF, extract text (and optionally metadata per page/section), and feed that into the same chunking + Chroma add flow.
2. **Chunking:** Keep RecursiveCharacterTextSplitter for speed, or use a hymn-aware splitter if you can detect hymn boundaries (e.g. by headings or “Lent” tags).
3. **Store metadata** (e.g. `season`, `lent`, `composer`, `era`) in Chroma if you can parse it, so later you can filter or prioritize Lent hymns.
4. **Same as A.4:** Bot in Actual Agent Folder using the new collection and Lent-focused prompt.

**Pros:** Single source of truth (PDF), room for metadata. **Cons:** More code and possibly more parsing work.

### Recommended order of operations
1. **Get something working quickly:** Option A — extract PDF to text, write to a folder, ingest into `"hymns"`, wire a small Gradio app to that collection with a Lent hymn picker prompt.
2. **Then refine:** If time allows, add PDF ingestion (Option B) and/or better chunking/metadata so “Lent” and composer/era show up reliably in retrieval and answers.

---

## 4. Concrete next steps

1. **Add a PDF → text step**
   - Install a PDF library in the template (or Actual Agent) env: e.g. `pip install pypdf` or `pip install pymupdf`.
   - Script or function: read `Solace AI Agent Case Study_Open Hymnal.pdf`, extract text (and optionally preserve section headings / “Lent” tags), write to `Actual Agent Folder/hymnal_text/` (e.g. one file per major section or one big file to start).

2. **Ingest into a dedicated hymnal collection**
   - Use `chroma_demo.ingest_folder(persist_dir="./chroma_db_hymnal", chroma_collection_name="hymns", folder="Actual Agent Folder/hymnal_text")` (or equivalent paths from where you run the script).
   - Confirm chunks are in Chroma (e.g. run `chroma_demo.py snippet` with `chroma_dir`/`collection` pointing at the new DB/collection).

3. **Point the bot at the hymnal**
   - In Actual Agent Folder: copy `gospel_bot.py` and `chroma_demo.py` (and `usage.py`, `.env`) and set `CHROMA_DIR`, `CHROMA_COLLECTION` to the hymnal DB and `"hymns"`.
   - Replace the system instructions with a Lent hymn-picker persona (e.g. “You help pastors choose a hymn for Lent using only the following excerpts from the Open Hymnal…”).

4. **Optional:** Add metadata (Lent, composer, era) to chunks during ingest if the PDF structure allows, and use Chroma `where` filters in `get_snippets` so retrieval can prefer Lent-tagged hymns.

---

## 5. Summary

| Item | Status |
|------|--------|
| Task clarity | Clear: Lent hymn picker, Open Hymnal, pastor-friendly, 3/2 prototype |
| Template | Solid: RAG + Gradio + Chroma; **no PDF** support |
| Actual Agent | Empty; ready for Lent bot + hymnal RAG |
| RAG gap | PDF → text → Chroma (new collection) + bot wired to that collection |
| Fast path | PDF → text files → existing ingest → new collection → adapted bot |

Once the PDF is in Chroma as a separate “hymns” collection and the bot uses that collection with a Lent-focused prompt, you’ll have a demonstrable PoC. Refinements (metadata, hymn-level chunking, filters) can follow.
