"""Runs the demo with a real AI model and saves its replies for replay."""

import os
import shutil
import sys

import demos.worksheet
import llm


def run(port=8000):
    """Run the demo with a real AI (needs .env) and save its replies"""
    os.environ["RECEIPTS_LLM"] = "record"
    try:
        llm.read_settings()
    except llm.LLMError as problem:
        sys.exit(f"Can't record: {problem}")
    questions = demos.worksheet.run(port, save_replies)
    if questions is None:
        print("Nothing was saved, because the worksheet was not finished.")


def save_replies(stage):
    """Only called when the worksheet passed, so a bad run never replaces good replies."""
    shutil.copy(stage.folder / "recorded.json", llm.RECORDED_FILE)
    print(f"\nSaved the real replies to {llm.RECORDED_FILE}")
