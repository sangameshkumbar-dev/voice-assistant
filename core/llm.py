import os
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

DEFAULT_SYSTEM_PROMPT = (
    "You are a helpful, concise AI voice assistant. "
    "Keep responses brief, friendly, and conversational in 1 to 2 short sentences since they will be spoken aloud. "
    "Never use markdown, asterisks, bullet points, or lists."
)

_gemini_client = None
_openai_client = None


def _get_gemini_client():
    global _gemini_client
    if _gemini_client is None:
        from google import genai
        api_key = os.getenv("GEMINI_API_KEY", "")
        if not api_key:
            raise ValueError("GEMINI_API_KEY is not set in .env")
        _gemini_client = genai.Client(api_key=api_key)
    return _gemini_client


def _get_openai_client():
    global _openai_client
    if _openai_client is None:
        from openai import OpenAI
        api_key = os.getenv("OPENAI_API_KEY", "")
        if not api_key:
            raise ValueError("OPENAI_API_KEY is not set in .env")
        _openai_client = OpenAI(api_key=api_key)
    return _openai_client


def generate_response(
    user_message: str,
    history: list[dict],
    model: Optional[str] = None,
    system_prompt: str = DEFAULT_SYSTEM_PROMPT,
    provider: Optional[str] = None,
) -> str:
    resolved = (provider or os.getenv("LLM_PROVIDER", "gemini")).lower()
    clean_history = [
        m for m in history[-6:]
        if m.get("content") and not m["content"].startswith("[LLM error")
    ]
    if resolved == "openai":
        return _openai(user_message, clean_history, model or "gpt-4o-mini", system_prompt)
    return _gemini(user_message, clean_history, model or "gemini-3.1-flash-lite", system_prompt)


def _gemini(user_message: str, history: list[dict], model: str, system_prompt: str) -> str:
    from google.genai import types

    client = _get_gemini_client()
    chat_history = [
        types.Content(
            role="user" if m["role"] == "user" else "model",
            parts=[types.Part(text=m["content"])]
        )
        for m in history
    ]

    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        max_output_tokens=150,
        temperature=0.7,
    )

    response = client.models.generate_content(
        model=model,
        contents=chat_history + [types.Content(role="user", parts=[types.Part(text=user_message)])],
        config=config,
    )

    try:
        text = response.text
        if text:
            return text.strip()
    except Exception:
        pass

    if response.candidates and response.candidates[0].content.parts:
        parts_text = "".join(
            p.text for p in response.candidates[0].content.parts
            if hasattr(p, "text") and p.text
        )
        if parts_text:
            return parts_text.strip()

    return "I am sorry, I could not process that. Could you please repeat?"


def _openai(user_message: str, history: list[dict], model: str, system_prompt: str) -> str:
    client = _get_openai_client()
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend({"role": m["role"], "content": m["content"]} for m in history)
    messages.append({"role": "user", "content": user_message})

    completion = client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=150,
        temperature=0.7,
    )
    return completion.choices[0].message.content.strip()
