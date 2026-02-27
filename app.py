"""Hugging Face Spaces entrypoint for the Hymnal Helper Gradio app."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType


def load_hymnal_module() -> ModuleType:
    root = Path(__file__).resolve().parent
    module_path = root / "Actual Agent Folder" / "hymnal_bot.py"
    spec = importlib.util.spec_from_file_location("hymnal_bot", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module from {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bot_module = load_hymnal_module()
demo = bot_module.demo


if __name__ == "__main__":
    demo.launch()
