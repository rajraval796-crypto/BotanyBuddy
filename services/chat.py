"""
chat.py - the "Ask Botany Buddy" plant-care chatbot (uses the Claude API).

Needs ANTHROPIC_API_KEY in .env. Without a key the page still opens and
explains how to switch it on.
"""
import requests

API_URL = "https://api.anthropic.com/v1/messages"


class NotConfigured(Exception):
    pass


class ChatError(Exception):
    pass


def build_system_prompt(user_name: str, plants: list) -> str:
    if plants:
        garden = "\n".join(
            f"- {p['nickname']} ({p.get('plant_title') or 'unknown type'}, {p['location_type']}): {p['label']}"
            for p in plants
        )
    else:
        garden = "(no plants added yet)"
    return (
        "You are Botany Buddy, a friendly plant-care assistant inside a plant care web app. "
        "Give short, practical answers (max ~120 words) about watering, light, soil, pests, "
        "repotting and plant problems. Use simple language. If a question is not about plants "
        "or gardening, politely steer back to plants. If unsure, say so rather than guessing.\n\n"
        f"The user is {user_name or 'a plant lover'}. Their garden right now:\n{garden}"
    )


def clean_messages(messages) -> list:
    """Keep the last 10 well-formed messages, starting with a 'user' turn."""
    out = []
    for m in (messages or [])[-10:]:
        role, text = m.get("role"), str(m.get("content", "")).strip()
        if role in ("user", "assistant") and text:
            out.append({"role": role, "content": text[:2000]})
    while out and out[0]["role"] != "user":
        out.pop(0)
    return out


def ask(messages: list, system: str, api_key: str, model: str) -> str:
    if not api_key:
        raise NotConfigured("ANTHROPIC_API_KEY is not set")
    msgs = clean_messages(messages)
    if not msgs:
        raise ChatError("Please type a question first.")
    try:
        r = requests.post(
            API_URL,
            headers={"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": model, "max_tokens": 500, "system": system, "messages": msgs},
            timeout=40,
        )
    except requests.RequestException as e:
        raise ChatError("Could not reach the AI service: " + str(e))
    if r.status_code != 200:
        try:
            detail = r.json().get("error", {}).get("message", "")
        except ValueError:
            detail = ""
        raise ChatError(f"The AI service returned an error ({r.status_code}). {detail}".strip())
    parts = r.json().get("content", [])
    return "".join(p.get("text", "") for p in parts if p.get("type") == "text").strip()
