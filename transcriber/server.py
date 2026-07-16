import asyncio
import base64
import logging
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sarvamai import AsyncSarvamAI

# Use logging instead of print() for non-blocking I/O
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger(__name__)

SARVAM_API_KEY = "sk_wn63fgzj_U4oEUIBpMCSqG4Asg2Weu8UO"

app = FastAPI(title="Live Transcriber")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

log.info("Loading Sarvam AI...")
client = AsyncSarvamAI(api_subscription_key=SARVAM_API_KEY)
log.info("Sarvam AI Ready")


@app.websocket("/ws/transcribe")
async def transcribe_stream(websocket: WebSocket):
    await websocket.accept()
    log.info("Client connected")

    try:
        async with client.speech_to_text_streaming.connect(
            model="saaras:v3",
            mode="translate",
            language_code="ml-IN",
            sample_rate="16000",
            # Use raw PCM — eliminates the 44-byte WAV header overhead per chunk
            # and avoids the extra wave.open() call on every audio packet
            input_audio_codec="pcm_s16le",
        ) as sarvam_ws:

            log.info("Sarvam WebSocket connected")

            # Task to forward audio from client to Sarvam
            async def forward_audio():
                while True:
                    try:
                        msg = await websocket.receive()
                        if "text" in msg and msg["text"] == "STOP":
                            # Flush any remaining audio before closing
                            await sarvam_ws.flush()
                            await sarvam_ws.close()
                            return
                        elif "bytes" in msg:
                            pcm_bytes = msg["bytes"]
                            # Send raw PCM — no WAV header needed because we set
                            # input_audio_codec="pcm_s16le" on the connection.
                            # base64 is still required by the SDK's JSON message protocol.
                            # encoding must be "audio/wav" — that's what the SDK's
                            # Pydantic model (AudioData) accepts as a Literal type.
                            # The actual format is controlled by input_audio_codec="pcm_s16le"
                            # set at connection time, so no WAV header is needed.
                            await sarvam_ws.transcribe(
                                audio=base64.b64encode(pcm_bytes).decode("utf-8"),
                                encoding="audio/wav",
                                sample_rate=16000,
                            )
                    except WebSocketDisconnect:
                        log.info("Client disconnected during audio forward")
                        return
                    except Exception as e:
                        log.warning(f"Forward error: {e}")
                        return

            # Task to forward transcripts from Sarvam to client
            async def forward_transcripts():
                try:
                    async for message in sarvam_ws:
                        if message.type == "data":
                            text = message.data.transcript
                            if text:
                                await websocket.send_json({"text": text})
                                log.info(f"Sent: {text}")
                except WebSocketDisconnect:
                    log.info("Client disconnected during transcript forward")
                except asyncio.CancelledError:
                    pass  # Normal shutdown — suppress the traceback
                except Exception as e:
                    log.warning(f"Transcript error: {e}")

            # Run both tasks simultaneously; if one finishes, cancel the other
            audio_task = asyncio.create_task(forward_audio())
            transcript_task = asyncio.create_task(forward_transcripts())

            # Wait for either task to complete (e.g. client sends STOP or disconnects)
            done, pending = await asyncio.wait(
                [audio_task, transcript_task],
                return_when=asyncio.FIRST_COMPLETED,
            )

            # Cancel any still-running task cleanly
            for task in pending:
                task.cancel()
                try:
                    await task
                except (asyncio.CancelledError, Exception):
                    pass

    except WebSocketDisconnect:
        log.info("Client disconnected")
    except Exception as e:
        log.error(f"Error: {e}")
    finally:
        log.info("Session ended")
        try:
            await websocket.close()
        except Exception:
            pass


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
