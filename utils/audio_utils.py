import base64


def autoplay_audio_html(audio_bytes: bytes, mime: str = "audio/mp3") -> str:
    b64 = base64.b64encode(audio_bytes).decode("utf-8")
    return f"""
    <audio autoplay controls style="width:100%; margin-top:8px;">
        <source src="data:{mime};base64,{b64}" type="{mime}">
    </audio>
    """
