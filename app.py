import os
import sys
import shutil
from pathlib import Path
from datetime import datetime
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, str(Path(__file__).parent))

_FFMPEG_KNOWN = (
    Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages"
    / "Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe"
    / "ffmpeg-9.1-full_build" / "bin"
)
if _FFMPEG_KNOWN.exists() and str(_FFMPEG_KNOWN) not in os.environ.get("PATH", ""):
    os.environ["PATH"] = str(_FFMPEG_KNOWN) + os.pathsep + os.environ.get("PATH", "")
elif not shutil.which("ffmpeg"):
    _found = False
    for _cand in [
        Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages",
        Path("C:/Program Files"),
        Path("C:/Program Files (x86)"),
    ]:
        if _cand.exists() and not _found:
            for _f in _cand.glob("**/ffmpeg.exe"):
                _bin = str(_f.parent)
                if _bin not in os.environ.get("PATH", ""):
                    os.environ["PATH"] = _bin + os.pathsep + os.environ.get("PATH", "")
                _found = True
                break

from core.stt import transcribe_audio
from core.tts import synthesize_speech, AVAILABLE_VOICES
from core.llm import generate_response, DEFAULT_SYSTEM_PROMPT
from utils.audio_utils import autoplay_audio_html
from database.mongodb import (
    create_session_collection_name,
    save_message,
    list_session_collections,
    get_session_messages,
)

st.set_page_config(
    page_title="AI Voice Assistant",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .main .block-container { padding-top: 1rem; padding-bottom: 2rem; }
    .chat-bubble {
        padding: 12px 18px;
        border-radius: 18px;
        margin: 6px 0;
        max-width: 80%;
        word-wrap: break-word;
        line-height: 1.5;
    }
    .user-bubble {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        margin-left: auto;
        border-bottom-right-radius: 4px;
    }
    .assistant-bubble {
        background: #f0f2f6;
        color: #1a1a2e;
        margin-right: auto;
        border-bottom-left-radius: 4px;
        border: 1px solid #e0e0e0;
    }
    .bubble-wrapper { display: flex; flex-direction: column; }
    .bubble-time { font-size: 0.72rem; color: #999; margin-top: 2px; }
    .user-time { text-align: right; }
    .assistant-time { text-align: left; }
    .stButton > button { width: 100%; text-align: left; }
    .header-title { font-size: 1.8rem; font-weight: 700; }
</style>
""", unsafe_allow_html=True)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "last_audio_html" not in st.session_state:
    st.session_state.last_audio_html = None
if "recorder_id" not in st.session_state:
    st.session_state.recorder_id = 0
if "session_collection" not in st.session_state:
    st.session_state.session_collection = create_session_collection_name()

def process_utterance(user_text: str, tts_voice: str, llm_model: str, system_prompt: str, provider: str):
    if not user_text.strip():
        return

    now = datetime.now().strftime("%H:%M")
    history_snapshot = list(st.session_state.messages)

    st.session_state.messages.append({
        "role": "user", "content": user_text, "time": now
    })
    try:
        save_message(
            st.session_state.session_collection,
            role="user",
            content=user_text,
            provider=provider,
            model=llm_model,
            voice=tts_voice,
        )
    except Exception as e:
        st.warning(f"MongoDB save failed: {e}")

    with st.spinner("🤔 Thinking…"):
        try:
            ai_text = generate_response(
                user_text,
                history=history_snapshot,
                model=llm_model,
                system_prompt=system_prompt,
                provider=provider,
            )
        except Exception as e:
            ai_text = f"Sorry, I had trouble answering that: {e}"

    audio_html = None
    with st.spinner("🔊 Speaking…"):
        try:
            audio_bytes, _ = synthesize_speech(ai_text, voice=tts_voice)
            audio_html = autoplay_audio_html(audio_bytes)
        except Exception as e:
            st.warning(f"Audio playback issue: {e}")

    st.session_state.messages.append({
        "role": "assistant", "content": ai_text, "time": now
    })
    st.session_state.last_audio_html = audio_html
    try:
        save_message(
            st.session_state.session_collection,
            role="assistant",
            content=ai_text,
            provider=provider,
            model=llm_model,
            voice=tts_voice,
        )
    except Exception as e:
        st.warning(f"MongoDB save failed: {e}")

with st.sidebar:
    st.markdown("## 🎙️ Voice Assistant")
    st.divider()

    if st.button("➕ New Chat Session", use_container_width=True):
        st.session_state.messages = []
        st.session_state.last_audio_html = None
        st.session_state.recorder_id += 1
        st.session_state.session_collection = create_session_collection_name()
        st.rerun()

    st.caption(f"🗄️ MongoDB (`myproject`): `{st.session_state.session_collection}`")

    try:
        saved_sessions = list_session_collections()
    except Exception:
        saved_sessions = []

    if saved_sessions:
        selected_past = st.selectbox(
            "📂 Past Sessions",
            ["(Current Session)"] + saved_sessions,
            index=0,
        )
        if selected_past != "(Current Session)" and selected_past != st.session_state.session_collection:
            st.session_state.session_collection = selected_past
            st.session_state.messages = get_session_messages(selected_past)
            st.session_state.last_audio_html = None
            st.rerun()

    if st.session_state.messages:
        chat_export = "\n\n".join([
            f"**{m['role'].capitalize()}** ({m.get('time', '')}):\n{m['content']}"
            for m in st.session_state.messages
        ])
        st.download_button(
            label="📥 Export Chat (.md)",
            data=chat_export,
            file_name=f"chat_{datetime.now().strftime('%Y%m%d_%H%M')}.md",
            mime="text/markdown",
            use_container_width=True,
        )

    st.divider()
    st.markdown("### ⚙️ Settings")

    provider_choice = st.selectbox("LLM Provider", ["gemini", "openai"], index=0)
    if provider_choice == "gemini":
        llm_model_options = ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.8-flash"]
    else:
        llm_model_options = ["gpt-4o-mini", "gpt-4o", "gpt-3.5-turbo"]
    llm_model = st.selectbox("LLM Model", llm_model_options)

    voice_name = st.selectbox("TTS Voice", list(AVAILABLE_VOICES.keys()))
    tts_voice = AVAILABLE_VOICES[voice_name]

    if st.button("🔊 Preview Voice", use_container_width=True):
        clean_name = voice_name.split()[0]
        try:
            p_bytes, _ = synthesize_speech(
                f"Hello, I am {clean_name}, your AI voice assistant.", voice=tts_voice
            )
            st.audio(p_bytes, format="audio/mp3", autoplay=True)
        except Exception as err:
            st.warning(f"Voice preview failed: {err}")

    language = st.selectbox(
        "STT Language",
        ["en-US", "en-GB", "es", "fr", "de", "hi", "ja", "zh"],
        index=0,
    )

    system_prompt = st.text_area(
        "System Prompt",
        value=DEFAULT_SYSTEM_PROMPT,
        height=100,
    )

    st.divider()
    st.markdown("### 🔑 API Keys")
    st.markdown(f"{'✅' if os.getenv('DEEPGRAM_API_KEY') else '❌'} Deepgram")
    st.markdown(f"{'✅' if os.getenv('GEMINI_API_KEY') else '❌'} Gemini")
    st.markdown(f"{'✅' if os.getenv('OPENAI_API_KEY') else '❌'} OpenAI")

st.markdown(
    '<div style="display:flex;align-items:center;gap:12px;margin-bottom:1rem">'
    '<span style="font-size:2.5rem">🎙️</span>'
    '<span class="header-title">AI Voice Assistant</span>'
    '</div>',
    unsafe_allow_html=True,
)

if st.session_state.messages:
    for i, msg in enumerate(st.session_state.messages):
        role = msg["role"]
        content = msg["content"]
        ts = msg.get("time", "")

        if role == "user":
            st.markdown(
                f'<div class="bubble-wrapper">'
                f'<div class="chat-bubble user-bubble">👤 {content}</div>'
                f'<div class="bubble-time user-time">{ts}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f'<div class="bubble-wrapper">'
                f'<div class="chat-bubble assistant-bubble">🤖 {content}</div>'
                f'<div class="bubble-time assistant-time">{ts}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
            if i == len(st.session_state.messages) - 1 and st.session_state.last_audio_html:
                st.markdown(st.session_state.last_audio_html, unsafe_allow_html=True)
else:
    st.markdown(
        '<div style="text-align:center;color:#999;padding:2.5rem 0;">'
        '🎙️ Speak or type a question to get started!'
        '</div>',
        unsafe_allow_html=True,
    )

st.divider()
tab_voice, tab_text = st.tabs(["🎤 Voice Input", "⌨️ Text Input"])

with tab_voice:
    try:
        from audiorecorder import audiorecorder
        st.caption("Click to record your voice, click again when done:")
        audio = audiorecorder("🎤 Start Recording", "⏹ Stop Recording", key=f"rec_{st.session_state.recorder_id}")

        if len(audio) > 0:
            st.audio(audio.export().read(), format="audio/wav")
            if st.button("📤 Send Voice Message", key=f"send_btn_{st.session_state.recorder_id}"):
                with st.spinner("🔍 Transcribing…"):
                    try:
                        audio_bytes = audio.export(format="wav").read()
                        result = transcribe_audio(audio_bytes, mime_type="audio/wav",
                                                  model="nova-2", language=language)
                        transcript = result.get("transcript", "").strip()
                        if transcript:
                            st.session_state.recorder_id += 1
                            process_utterance(transcript, tts_voice=tts_voice,
                                              llm_model=llm_model, system_prompt=system_prompt,
                                              provider=provider_choice)
                            st.rerun()
                        else:
                            st.warning("No speech detected. Please speak closer to the mic.")
                    except Exception as e:
                        st.error(f"Transcription failed: {e}")

    except ImportError:
        st.warning("📦 `streamlit-audiorecorder` not installed.")

    st.markdown("**Or upload an audio file:**")
    uploaded_file = st.file_uploader(
        "Upload audio",
        type=["wav", "mp3", "webm", "ogg", "m4a"],
        key="audio_upload",
    )
    if uploaded_file is not None:
        st.audio(uploaded_file)
        if st.button("📤 Send Uploaded Audio", key="upload_btn"):
            with st.spinner("🔍 Transcribing…"):
                try:
                    result = transcribe_audio(uploaded_file.read(),
                                             mime_type=uploaded_file.type or "audio/wav",
                                             model="nova-2", language=language)
                    transcript = result.get("transcript", "").strip()
                    if transcript:
                        process_utterance(transcript, tts_voice=tts_voice,
                                          llm_model=llm_model, system_prompt=system_prompt,
                                          provider=provider_choice)
                        st.rerun()
                    else:
                        st.warning("No speech detected in the audio file.")
                except Exception as e:
                    st.error(f"Transcription failed: {e}")

with tab_text:
    with st.form("text_form", clear_on_submit=True):
        user_text = st.text_input("Type your message or follow-up question:", placeholder="Ask anything…")
        col_send, col_clear = st.columns([3, 1])
        with col_send:
            submitted = st.form_submit_button("📨 Send", use_container_width=True)
        with col_clear:
            st.form_submit_button("🧹 Clear", use_container_width=True)

    if submitted and user_text.strip():
        process_utterance(user_text, tts_voice=tts_voice, llm_model=llm_model,
                          system_prompt=system_prompt, provider=provider_choice)
        st.rerun()

followup = st.chat_input("Ask a follow-up question here…")
if followup and followup.strip():
    process_utterance(followup, tts_voice=tts_voice, llm_model=llm_model,
                      system_prompt=system_prompt, provider=provider_choice)
    st.rerun()
