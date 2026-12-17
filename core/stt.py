import os
from dotenv import load_dotenv
import httpx

load_dotenv()

DEEPGRAM_STT_URL = "https://api.deepgram.com/v1/listen"
_http_client = httpx.Client(timeout=20.0)


def transcribe_audio(
    audio_bytes: bytes,
    mime_type: str = "audio/webm",
    model: str = "nova-2",
    language: str = "en-US",
    smart_format: bool = True,
    punctuate: bool = True,
    diarize: bool = False,
) -> dict:
    api_key = os.getenv("DEEPGRAM_API_KEY", "")
    if not api_key:
        raise ValueError("DEEPGRAM_API_KEY is not set in .env")

    params = {
        "model": model,
        "language": language,
        "smart_format": str(smart_format).lower(),
        "punctuate": str(punctuate).lower(),
        "diarize": str(diarize).lower(),
    }
    headers = {
        "Authorization": f"Token {api_key}",
        "Content-Type": mime_type,
    }

    response = _http_client.post(DEEPGRAM_STT_URL, params=params, headers=headers, content=audio_bytes)
    response.raise_for_status()
    data = response.json()

    try:
        alt = data["results"]["channels"][0]["alternatives"][0]
        transcript = alt.get("transcript", "").strip()
        confidence = alt.get("confidence", 0.0)
        words = alt.get("words", [])
    except (KeyError, IndexError):
        transcript, confidence, words = "", 0.0, []

    return {"transcript": transcript, "confidence": confidence, "words": words, "raw": data}
