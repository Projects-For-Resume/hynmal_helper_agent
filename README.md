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

This Space runs the Hymnal Helper bot, powered by:
- Gradio UI
- Chroma DB retrieval (`chroma_db_hymnal`, collection `hymns`)
- OpenAI Responses API (`gpt-5-nano`)

## Required Space Secret

Add this secret in your Hugging Face Space settings:

- `OPENAI_API_KEY`: your OpenAI API key

## Notes

- The app reads prompt and role instructions from:
  - `Actual Agent Folder/prompt.md`
  - `Actual Agent Folder/role.md`
- Conversation logs are written to:
  - `Actual Agent Folder/log conversations/`
- Chroma data is loaded from:
  - `chroma_db_hymnal/`
