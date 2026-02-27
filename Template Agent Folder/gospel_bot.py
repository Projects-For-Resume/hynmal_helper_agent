#
# pip install gradio openai python-dotenv
#
from pathlib import Path
from time import time
from typing import List, Dict
import os

import gradio as gr
from dotenv import load_dotenv
from openai import Client  # match the template style

from chroma_demo import get_snippets
from usage import print_usage  # follow the template name exactly


# ----------------- Configuration -----------------

CONVERSATION_PATH = Path("conversation.md")
CHROMA_DIR = "./chroma_db"
CHROMA_COLLECTION = "talks"
MODEL_NAME = "gpt-5.1"  # template uses gpt-5.1; change if your assignment wants another

load_dotenv()
client = Client()


# ----------------- Logging helpers -----------------

def append_conversation_markdown(
    user_message: str,
    assistant_message: str,
    snippets: List[str],
    usage_markdown: str,
) -> None:
    """
    Append one chat turn to conversation.md in Markdown format,
    including retrieved snippets and usage summary.
    """
    with CONVERSATION_PATH.open("a", encoding="utf-8") as f:
        f.write("\n\n---\n\n")
        f.write("**User:**\n\n")
        f.write(user_message)
        f.write("\n\n**Assistant:**\n\n")
        f.write(assistant_message)

        if snippets:
            f.write("\n\n**Retrieved snippets:**\n\n```text\n")
            f.write("\n\n".join(snippets))
            f.write("\n```\n")

        if usage_markdown:
            f.write("\n\n**Usage:**\n\n```text\n")
            f.write(usage_markdown)
            f.write("\n```\n")


# ----------------- Chat / RAG logic -----------------

def answer_question(message: str, history: List[Dict]) -> str:
    """
    Gradio ChatInterface function.

    Patterned after the template:

    - load env (done at module import)
    - start timer
    - call Client with a given model
    - print_usage(model, resp.usage)
    """
    # 1) Retrieve doctrinal context from Chroma
    snippets = get_snippets(
        chroma_dir=CHROMA_DIR,
        collection=CHROMA_COLLECTION,
        query=message,
        n_results=5,
    )
    context_text = "\n\n".join(snippets)

    system_instructions = (
        "You are a seminary teacher for the church of Jesus Christ of Latter-Day Saints"
        "\n\n"
        "You are helping your students understand concepts from the last General Conference"
        "\n\n"
        "Don't use any sources except from the General Conference talks given to you from the RAG/ChromaDB"
    )

    # In the template, they separate 'instructions' and 'input'. We mimic that here.
    instructions = system_instructions
    prompt = (
        f"User question:\n{message}\n\n"
        f"Relevant excerpts from talks:\n\n{context_text}"
    )

    # 2) Call the model following the template pattern
    start = time()

    # For chat-like behavior with the Responses API, we can treat `prompt` as input text.
    # If your course wants the older chat.completions API instead, we can switch, but
    # this mirrors the template's `client.responses.*` usage.
    resp = client.responses.create(
        model=MODEL_NAME,
        input=prompt,
        instructions=instructions,
    )

    elapsed = round(time() - start, 2)

    # In the template, they use resp.output_text / resp.output_parsed depending on type.
    # For a plain text response we can do:
    #   resp.output[0].content[0].text  (for Responses API),
    # but depending on the SDK version you may have `resp.output[0].content[0].text`
    # or `resp.output_text`. If your template uses resp.output_text, you can mirror that.
    try:
        # Newer responses SDKs often expose this convenience:
        answer = resp.output[0].content[0].text
    except Exception:
        # Fallback if your SDK exposes .output_text
        answer = getattr(resp, "output_text", "")

    # 3) Print timing + usage using usage.py, template-style
    print(f"Took {elapsed} seconds\n")
    print_usage(MODEL_NAME, resp.usage)

    # 4) Optionally turn usage into markdown text for the log
    # If usage.py also provides a Markdown helper (like formatusagemarkdown), you can import it
    # and use it here. Otherwise, we can just stringify resp.usage.
    usage_md = str(resp.usage)

    # 5) Append this turn to conversation.md
    append_conversation_markdown(
        user_message=message,
        assistant_message=answer,
        snippets=snippets,
        usage_markdown=usage_md,
    )

    return answer


# ----------------- Gradio app -----------------

demo = gr.ChatInterface(
    fn=answer_question,
    title="Gospel Bot",
    description="Ask doctrinal questions grounded in your ingested General Conference talks.",
)


def main():
    demo.launch()


if __name__ == "__main__":
    main()
