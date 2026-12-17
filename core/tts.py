import os
import hashlib
from pathlib import Path
from dotenv import load_dotenv
import httpx

load_dotenv()

DEEPGRAM_TTS_URL = "https://api.deepgram.com/v1/speak"
CACHE_DIR = Path(__file__).parent.parent / "audio_cache"
CACHE_DIR.mkdir(exist_ok=True)

_http_client = httpx.Client(timeout=20.0)

AVAILABLE_VOICES = {
    "Asteria (Female, US)": "aura-asteria-en",
    "Luna (Female, US)": "aura-luna-en",
    "Stella (Female, US)": "aura-stella-en",
    "Athena (Female, UK)": "aura-athena-en",
    "Hera (Female, US)": "aura-hera-en",
    "Orion (Male, US)": "aura-orion-en",
    "Arcas (Male, US)": "aura-arcas-en",
    "Perseus (Male, US)": "aura-perseus-en",
    "Angus (Male, Irish)": "aura-angus-en",
    "Orpheus (Male, US)": "aura-orpheus-en",
    "Helios (Male, UK)": "aura-helios-en",
    "Zeus (Male, US)": "aura-zeus-en",
}


def synthesize_speech(text: str, voice: str = "aura-asteria-en", encoding: str = "mp3") -> tuple[bytes, str]:
    api_key = os.getenv("DEEPGRAM_API_KEY", "")
    if not api_key:
        raise ValueError("DEEPGRAM_API_KEY is not set in .env")

    cache_path = str(CACHE_DIR / f"{hashlib.md5(f'{voice}:{text}'.encode()).hexdigest()}.mp3")

    if Path(cache_path).exists():
        return Path(cache_path).read_bytes(), cache_path

    headers = {"Authorization": f"Token {api_key}", "Content-Type": "application/json"}
    response = _http_client.post(
        DEEPGRAM_TTS_URL,
        headers=headers,
        json={"text": text},
        params={"model": voice, "encoding": encoding}
    )

    response.raise_for_status()
    audio_bytes = response.content
    Path(cache_path).write_bytes(audio_bytes)
    return audio_bytes, cache_path
