---
title: Hymnal Helper Demo
emoji: "\U0001F3B5"
colorFrom: blue
colorTo: green
sdk: gradio
app_file: app.py
pinned: false
---

# Hymnal Helper (Open Hymnal RAG Demo)

Hymnal Helper is a pastor-friendly prototype that recommends hymns for worship planning (especially Lent) using Open Hymnal metadata and aliases, then explains the suggestions in plain language with source-grounded context. It is built to be easy to test quickly and to collect practical feedback from non-technical users.

Hymnal Helper is a retrieval-augmented chatbot designed to help pastors and worship planners find hymns from the Open Hymnal index.

It uses:
- Gradio for the chat interface
- ChromaDB for retrieval
- OpenAI Responses API (`gpt-5-nano`) for generated recommendations

## What The Bot Does

- Suggests hymns based on season, theme, and difficulty
- Returns grounded answers from the indexed hymn data
- Supports alternate hymn names via alias metadata
- Streams responses so users see output as it is generated

## How To Use The Chatbot

1. Open the app and ask a planning question.
2. Include any constraints you care about (season, tone, complexity, tune familiarity).
3. Review recommendations and ask follow-up questions to refine the list.

### Example Prompts

- "Suggest three Lent hymns with moderate complexity."
- "Give me Lenten options focused on repentance and trust."
- "What hymn in Lent has familiar aliases for a mixed congregation?"
- "Compare two Lent hymns by tune, complexity, and composer."

## How Grounding Works

- Retrieved snippets come from `open_hymnal_index_for_chroma.jsonl`.
- On first run, the app builds the `hymns` collection in ChromaDB if it does not exist.
- Retrieval is used as context for the model response to improve relevance and accuracy.

## Logging

- Each chat session is written to a timestamped markdown file in:
  - `Actual Agent Folder/log conversations/`
- Each turn logs:
  - user input
  - assistant response
  - retrieved snippets
  - token usage/cost summary
  - latency metrics (including time to first token)

## Required Secret (Hugging Face Spaces)

Add this secret in Space settings:

- `OPENAI_API_KEY` = your OpenAI API key value

## Local Run

From project root:

```bash
python3 "Actual Agent Folder/hymnal_bot.py"
```

Or with virtual environment Python:

```bash
"/Users/jakesslave/Solace Intership Project/venv/bin/python" "Actual Agent Folder/hymnal_bot.py"
```

## Configuration Files

- Chat behavior instructions:
  - `Actual Agent Folder/role.md`
  - `Actual Agent Folder/prompt.md`
- Main app logic:
  - `Actual Agent Folder/hymnal_bot.py`
- Space entrypoint:
  - `app.py`

## Known Notes

- First query on a fresh deployment can be slower while embeddings/collection are initialized.
- This demo is optimized for practical pastor feedback, not exhaustive theological analysis.
