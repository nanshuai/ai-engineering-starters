"""Explicit opt-in to a Chat Completions compatible endpoint."""

import os

import httpx


def complete(messages, *, tools=None):
    url = os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions"
    payload = {"model": os.environ["LLM_MODEL"], "messages": messages, "temperature": 0}
    if tools:
        payload["tools"] = tools
    headers = {}
    if key := os.getenv("LLM_API_KEY"):
        headers["Authorization"] = "Bearer " + key
    response = httpx.post(url, json=payload, headers=headers, timeout=30)
    response.raise_for_status()
    body = response.json()
    return body["choices"][0]["message"], body.get("usage", {}).get("total_tokens", 0)
