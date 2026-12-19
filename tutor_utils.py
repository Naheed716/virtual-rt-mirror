"""Bounded requests to the external educational tutor service."""

from __future__ import annotations

import urllib.parse

import requests


MAX_QUESTION_CHARACTERS = 1500
MAX_ANSWER_CHARACTERS = 4000


def fetch_tutor_answer(question: str, instruction: str) -> str:
    """Fetch a bounded tutor answer without logging or exposing the prompt."""
    question = question.strip()
    if not question or len(question) > MAX_QUESTION_CHARACTERS:
        raise ValueError(
            f"Question must contain 1 to {MAX_QUESTION_CHARACTERS} characters."
        )

    prompt = (
        "You are an Advanced Radiotherapy Physics professor. "
        f"{instruction} Question: {question}"
    )
    encoded_prompt = urllib.parse.quote(prompt)
    response = requests.get(
        f"https://text.pollinations.ai/{encoded_prompt}",
        timeout=(5, 20),
    )
    response.raise_for_status()
    answer = response.text[:MAX_ANSWER_CHARACTERS].strip()
    return answer or "No answer, please try again."
