import streamlit as st
import sounddevice as sd
import numpy as np
import websocket
import json
import threading
import queue
import time

WS_URL = "ws://localhost:8000/ws/transcribe"
SAMPLE_RATE = 16000
# Reduced from 0.5s → 0.25s for lower first-transcription latency
CHUNK_DURATION = 0.25

st.set_page_config(page_title="Live Transcriber", layout="wide")
st.title("Live Transcriber")
st.caption("Real-time Malayalam + English (Manglish) Transcription")

if "transcript" not in st.session_state:
    st.session_state.transcript = ""
if "recording" not in st.session_state:
    st.session_state.recording = False
if "audio_queue" not in st.session_state:
    # maxsize=40 prevents unbounded memory growth if the server is slow
    st.session_state.audio_queue = queue.Queue(maxsize=40)
if "text_queue" not in st.session_state:
    st.session_state.text_queue = queue.Queue()


def capture_audio(stop_event, audio_queue):
    def audio_callback(indata, frames, timestamp, status):
        if status:
            print(f"Audio status: {status}")
        pcm_bytes = (indata[:, 0] * 32767).astype(np.int16).tobytes()
        try:
            # Non-blocking put; drop the oldest chunk if the queue is full
            audio_queue.put_nowait(pcm_bytes)
        except queue.Full:
            try:
                audio_queue.get_nowait()  # drop oldest
            except queue.Empty:
                pass
            audio_queue.put_nowait(pcm_bytes)

    block_size = int(SAMPLE_RATE * CHUNK_DURATION)
    with sd.InputStream(
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype=np.float32,
        blocksize=block_size,
        callback=audio_callback,
    ):
        while not stop_event.is_set():
            time.sleep(0.01)


def stream_to_server(stop_event, audio_queue, text_queue):
    try:
        ws = websocket.create_connection(WS_URL, timeout=5)
        print("Connected to server")
    except Exception as e:
        print(f"Connection failed: {e}")
        return

    def receive_thread():
        # Set timeout once — avoids a syscall on every loop iteration
        ws.settimeout(0.5)
        while not stop_event.is_set():
            try:
                response = json.loads(ws.recv())
                if response.get("text"):
                    text_queue.put(response["text"])
                    print(f"Received: {response['text']}")
            except websocket.WebSocketTimeoutException:
                continue
            except Exception as e:
                print(f"Recv error: {e}")
                break

    recv_t = threading.Thread(target=receive_thread, daemon=True)
    recv_t.start()

    try:
        while not stop_event.is_set():
            try:
                data = audio_queue.get(timeout=0.1)
                ws.send_binary(data)
            except queue.Empty:
                continue

        ws.send("STOP")
    except Exception as e:
        print(f"Stream error: {e}")
    finally:
        ws.close()


col1, col2 = st.columns([1, 3])

with col1:
    st.subheader("Controls")

    if not st.session_state.recording:
        if st.button("Start Transcription", type="primary", use_container_width=True):
            st.session_state.recording = True
            st.session_state.transcript = ""

            while not st.session_state.audio_queue.empty():
                st.session_state.audio_queue.get()
            while not st.session_state.text_queue.empty():
                st.session_state.text_queue.get()

            stop_event = threading.Event()

            t_capture = threading.Thread(
                target=capture_audio,
                args=(stop_event, st.session_state.audio_queue),
                daemon=True,
            )
            t_stream = threading.Thread(
                target=stream_to_server,
                args=(stop_event, st.session_state.audio_queue, st.session_state.text_queue),
                daemon=True,
            )
            t_capture.start()
            t_stream.start()

            st.session_state.stop_event = stop_event
            st.rerun()
    else:
        if st.button("Stop", type="secondary", use_container_width=True):
            st.session_state.recording = False
            st.session_state.stop_event.set()
            time.sleep(1)
            st.rerun()

    st.info("**Status:** " + ("🔴 Listening..." if st.session_state.recording else "⏸ Standby"))

with col2:
    st.subheader("Live Transcript")

    # Pull new text from queue without blocking
    if st.session_state.recording:
        while not st.session_state.text_queue.empty():
            try:
                new_text = st.session_state.text_queue.get_nowait()
                st.session_state.transcript += " " + new_text
            except queue.Empty:
                break

    st.text_area(
        "Transcription",
        value=st.session_state.transcript,
        height=400,
        placeholder="Transcribed text will appear here...",
    )

    if st.session_state.transcript:
        st.download_button(
            "Download Transcript",
            data=st.session_state.transcript.strip(),
            file_name="transcript.txt",
            mime="text/plain",
        )

# Rerun every 500ms while recording — halved from the original 300ms rerun cycle
# because chunks are now 250ms so there's less need to poll more frequently
if st.session_state.recording:
    time.sleep(0.5)
    st.rerun()
