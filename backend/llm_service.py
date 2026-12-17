import asyncio
from fractions import Fraction
import os
import tempfile
import time
from typing import Generator
import av
import edge_tts
from groq import Groq
from simli import SimliClient, SimliConfig
import streamlit as st

LLM_MODEL = "openai/gpt-oss-120b"
STT_MODEL = "whisper-large-v3-turbo"
TTS_VOICE = "en-US-AvaNeural"  # Warm, natural female voice


def get_groq_client() -> Groq:
    """Loads GROQ_API_KEY from Streamlit secrets or environment variables."""
    api_key = None
    try:
        api_key = st.secrets.get("GROQ_API_KEY")
    except Exception:
        pass

    if not api_key:
        api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise ValueError("Missing GROQ_API_KEY. Set it in .streamlit/secrets.toml or .env")

    return Groq(api_key=api_key)


def stream_chat_completion(messages: list[dict[str, str]]) -> Generator[str, None, None]:
    """Yields text tokens in real time from Groq and logs TTFT telemetry."""
    client = get_groq_client()
    start_time = time.perf_counter()
    first_token_logged = False

    stream = client.chat.completions.create(
        model=LLM_MODEL,
        messages=messages,
        temperature=0.75,
        max_tokens=300,
        stream=True,
    )

    for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            if not first_token_logged:
                ttft_ms = (time.perf_counter() - start_time) * 1000
                print(f"[Telemetry] Groq LLM TTFT: {ttft_ms:.1f} ms")
                first_token_logged = True
            yield delta


def transcribe_audio_bytes(audio_bytes: bytes, filename: str = "input.wav") -> str:
    """Transcribes user microphone audio via Groq Whisper."""
    client = get_groq_client()
    start_time = time.perf_counter()

    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        with open(tmp_path, "rb") as audio_file:
            transcription = client.audio.transcriptions.create(
                file=(filename, audio_file.read()),
                model=STT_MODEL,
                response_format="text",
            )
        stt_ms = (time.perf_counter() - start_time) * 1000
        print(f"[Telemetry] Groq Whisper STT: {stt_ms:.1f} ms")
        return str(transcription).strip()
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


async def _synthesize_speech_async(text: str) -> bytes:
    communicate = edge_tts.Communicate(text, TTS_VOICE)
    audio_chunks = bytearray()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_chunks.extend(chunk["data"])
    return bytes(audio_chunks)


def generate_tts_audio(text: str) -> bytes:
    """Generates MP3 bytes from text using free edge-tts."""
    start_time = time.perf_counter()
    audio_bytes = asyncio.run(_synthesize_speech_async(text))
    tts_ms = (time.perf_counter() - start_time) * 1000
    print(f"[Telemetry] edge-tts Synthesis: {tts_ms:.1f} ms")
    return audio_bytes


# -------------------------------------------------------------------------
# SIMLI LIP-SYNC VIDEO GENERATION
# -------------------------------------------------------------------------
def _mp3_bytes_to_pcm16_16k_mono(mp3_bytes: bytes) -> bytes:
    """Converts edge-tts MP3 bytes into raw PCM16, 16 kHz, mono bytes for Simli."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
        tmp.write(mp3_bytes)
        tmp_path = tmp.name

    try:
        container = av.open(tmp_path)
        resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
        pcm_chunks = bytearray()

        for frame in container.decode(audio=0):
            for resampled in resampler.resample(frame):
                pcm_chunks.extend(bytes(resampled.planes[0]))
        container.close()
        return bytes(pcm_chunks)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


async def _generate_simli_video_async(pcm_audio: bytes, raw_mp4_path: str) -> str:
    api_key = os.getenv("SIMLI_API_KEY") or st.secrets.get("SIMLI_API_KEY")
    face_id = os.getenv("SIMLI_FACE_ID") or st.secrets.get("SIMLI_FACE_ID")

    if not api_key or not face_id:
        raise ValueError("Missing SIMLI_API_KEY or SIMLI_FACE_ID in .env / secrets.toml")

    # PCM16 mono @ 16 kHz = 32,000 bytes/sec
    duration_sec = max(0.5, len(pcm_audio) / 32000.0)
    fps = 25
    max_frames = int(duration_sec * fps) + 5

    async with SimliClient(
        api_key=api_key,
        config=SimliConfig(faceId=face_id, handleSilence=False),
    ) as connection:
        await connection.send(pcm_audio)

        output = av.open(raw_mp4_path, mode="w")
        video_stream = None
        frame_count = 0

        async for frame in connection.getVideoStreamIterator(targetFormat="rgb24"):
            if video_stream is None:
                video_stream = output.add_stream("h264", rate=fps)
                video_stream.width = frame.width
                video_stream.height = frame.height
                video_stream.pix_fmt = "yuv420p"

            frame.pts = frame_count
            frame.time_base = Fraction(1, fps)
            for packet in video_stream.encode(frame):
                output.mux(packet)

            frame_count += 1
            if frame_count >= max_frames:
                break

        if video_stream is not None:
            for packet in video_stream.encode():
                output.mux(packet)

        output.close()

    return raw_mp4_path


def _mux_audio_into_mp4(video_mp4_path: str, mp3_bytes: bytes, final_mp4_path: str) -> str:
    """Combines the video stream and TTS audio into a single MP4 with clean timestamps."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
        tmp.write(mp3_bytes)
        mp3_path = tmp.name

    try:
        v_in = av.open(video_mp4_path)
        a_in = av.open(mp3_path)
        out = av.open(final_mp4_path, mode="w")

        v_src = v_in.streams.video[0]
        fps = 25
        v_dst = out.add_stream("h264", rate=fps)
        v_dst.width = v_src.width
        v_dst.height = v_src.height
        v_dst.pix_fmt = "yuv420p"

        a_dst = out.add_stream("aac", rate=44100, layout="mono")
        resampler = av.AudioResampler(format="fltp", layout="mono", rate=44100)

        v_idx = 0
        for frame in v_in.decode(v_src):
            frame.pts = v_idx
            frame.time_base = Fraction(1, fps)
            v_idx += 1
            for packet in v_dst.encode(frame):
                out.mux(packet)
        for packet in v_dst.encode():
            out.mux(packet)

        a_pts = 0
        for frame in a_in.decode(audio=0):
            for r_frame in resampler.resample(frame):
                r_frame.pts = a_pts
                r_frame.time_base = Fraction(1, 44100)
                a_pts += r_frame.samples
                for packet in a_dst.encode(r_frame):
                    out.mux(packet)
        for packet in a_dst.encode():
            out.mux(packet)

        v_in.close()
        a_in.close()
        out.close()
        return final_mp4_path
    finally:
        if os.path.exists(mp3_path):
            os.remove(mp3_path)


def generate_avatar_video(text: str) -> str:
    """Generates TTS audio -> renders lip-synced video -> muxes audio + video cleanly."""
    mp3_bytes = generate_tts_audio(text)
    pcm_bytes = _mp3_bytes_to_pcm16_16k_mono(mp3_bytes)

    ts = int(time.time())
    raw_mp4 = os.path.join(tempfile.gettempdir(), f"may_raw_{ts}.mp4")
    final_mp4 = os.path.join(tempfile.gettempdir(), f"may_reply_{ts}.mp4")

    asyncio.run(_generate_simli_video_async(pcm_bytes, raw_mp4))
    _mux_audio_into_mp4(raw_mp4, mp3_bytes, final_mp4)

    if os.path.exists(raw_mp4):
        os.remove(raw_mp4)

    return final_mp4