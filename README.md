# 🤟 ISL Live Interpreter

A real-time **spoken language → Indian Sign Language (ISL)** interpreter system. Type text continuously and the system automatically detects sentence boundaries, fetches the sign language animation, and plays it back on a connected display — with no lag between sentences.

Built as a simulation of a live speech-to-ISL pipeline (e.g. for classrooms, accessibility kiosks, or conference captioning). The text input can later be swapped for a microphone feed using the Web Speech API with zero other code changes.

---

## Demo Flow

```
[Input Console]                [Python Proxy]            [sign-mt Cloud]
  User types text   ──POST──►  /api/translate  ──GET──►  Cloud Function
  Sentence detected            (server-to-server)         Returns .pose binary
  Pre-fetch starts  ◄──binary──────────────────────────────────────────
  Cache in IndexedDB
  Broadcast cache_key ──────────────────────────────────►  [Output Display]
                                                            Read from IndexedDB
                                                            Create Blob URL
                                                            Queue → play ISL
                                                            Show caption
```

---

## Features

### Input Console (`/`)
| Feature | Description |
|---------|-------------|
| **Auto-sentence detection** | Monitors keystrokes and triggers translation the moment `.`, `?`, `!`, or `…` is followed by a space |
| **2-second debounce** | If the user pauses typing for 2 seconds, the remaining buffer is auto-sent even without punctuation |
| **Force send** | `Enter` key or the **Send Now** button flushes the current buffer immediately |
| **Minimum word filter** | Fragments under 2 words are ignored to prevent noise |
| **Pre-fetching** | Translation request fires the instant a sentence boundary is detected — not after the previous animation ends |
| **Sentence log** | Every sentence appears as a card with a live status badge: `⟳ Fetching → ⏳ Queued → ▶ Playing → ✓ Done` |
| **Two-way status sync** | Output display echoes `now_playing` and `done` events back so the log updates in real time |
| **Language selector** | English (`en`) or Malayalam (`ml`) spoken input; ISL (`ins`) is always the sign output |

### Output Display (`/output`)
| Feature | Description |
|---------|-------------|
| **Playback queue** | Incoming poses enqueue without interrupting the current animation |
| **Back-to-back chaining** | Polls `player.ended` and `currentTime ≥ duration` at 150 ms; starts the next pose immediately when the current one finishes |
| **Live caption bar** | Sentence text slides in at the bottom of the screen for each animation, re-animates on every change |
| **Queue indicator** | A pill badge in the top-right shows how many poses are waiting (e.g. `● 2 more queued`) |
| **Memory management** | Previous `Blob URL`s are revoked via `URL.revokeObjectURL()` after each animation to prevent memory leaks |

### Performance & Caching
| Layer | Mechanism | Scope |
|-------|-----------|-------|
| **Browser IndexedDB** | Primary cache — stores pose binaries persistently, shared across both tabs on the same origin | Survives server restarts and page refreshes |
| **Server LRU Cache** | Python in-memory cache (max 128 entries) — avoids duplicate Cloud Function calls within the same server session | Lives only while the server is running |
| **Blob URL** | Pose binary is served to `pose-viewer` as an in-memory `blob:` URL — zero HTTP round-trips for rendering | Per-animation, revoked after use |
| **Self-hosted pose-viewer** | The `pose-viewer` web component JS bundle is served from `/static/pose-viewer/` instead of a CDN — eliminates the external network request on every page load | Permanent |

---

## Architecture

```
python-sign-translate/
├── app.py                  # FastAPI server — thin proxy only
└── static/
    ├── index.html          # Input console (ISL Live Interpreter UI)
    ├── output.html         # Output display (pose animation + captions)
    └── pose-viewer/        # Self-hosted pose-viewer@1.2.0 bundle
        ├── pose-viewer.esm.js      # ESM entry point
        ├── index.esm.js            # Main component (579 KB)
        ├── p-D-gcOVF9.js           # Stencil runtime chunk
        ├── p-DQuL1Twl.js           # Stencil utility chunk
        └── p-359ca253.entry.js     # Component entry chunk
```

### Why Python at all?

The [sign-mt Cloud Function](https://sign.mt/) blocks direct browser calls (it checks `Referer`/`User-Agent` headers). Python acts as a **thin server-side proxy** — it makes the request without browser headers, then forwards the raw binary back to the browser. Python does **no processing** of the pose data — no base64 encoding, no disk writes, no WebSocket relay.

### Inter-tab communication

Both pages run in the same browser on the same machine. Instead of routing data through the server (slow), they communicate directly via two browser APIs:

- **`BroadcastChannel('sign-translate')`** — sends tiny cache key strings between the input and output tabs in < 0.1 ms
- **`IndexedDB`** — stores pose binaries, shared across all same-origin tabs; input page writes, output page reads independently

No WebSocket server. No file system. No data copying between tabs.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, FastAPI, uvicorn, httpx |
| Frontend | Vanilla HTML + CSS + JavaScript (no build step) |
| Sign rendering | [`pose-viewer`](https://github.com/sign-language-processing/pose-viewer) v1.2.0 (Stencil.js web component) |
| Pose data source | [sign-mt Cloud Function](https://us-central1-sign-mt.cloudfunctions.net/spoken_text_to_signed_pose) |
| Inter-tab IPC | [BroadcastChannel API](https://developer.mozilla.org/en-US/docs/Web/API/BroadcastChannel) |
| Client-side cache | [IndexedDB API](https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API) |

---

## Setup & Running

### Prerequisites
- Python 3.12+
- pip

### Install dependencies

```bash
python3 -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install fastapi uvicorn httpx
```

### Start the server

```bash
# Option A — run via Python (recommended, enables auto-reload)
source venv/bin/activate
python app.py

# Option B — run via uvicorn directly
source venv/bin/activate
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

### Open the app

| Page | URL | Purpose |
|------|-----|---------|
| Input Console | http://127.0.0.1:8000/ | Type text, control translations |
| Output Display | http://127.0.0.1:8000/output | Show sign language animation |

Open both URLs in separate browser tabs (or windows). On a presentation setup, move the output tab to a projector/second screen.

---

## Usage

1. Open the **Output Display** tab first so it is connected and ready.
2. Open the **Input Console** tab.
3. Start typing a sentence. When you type `.`, `?`, or `!` followed by a space, the sentence is automatically extracted and sent.
4. The Output Display will show the ISL animation with a caption. Multiple sentences queue and play back-to-back with no gaps.

### Keyboard shortcuts

| Key | Action |
|-----|--------|
| Type `.` / `?` / `!` + space | Auto-send sentence |
| `Enter` | Force-send current buffer (no punctuation needed) |
| 2-second pause | Auto-sends remaining text if ≥ 2 words |

---

## API Reference

### `POST /api/translate`

Fetches a `.pose` binary from the sign-mt Cloud Function and returns it directly. Responses are cached in-memory (LRU, max 128 entries) for the server session.

**Request body:**
```json
{
  "text":   "Hello, how are you?",
  "spoken": "en",
  "signed": "ins"
}
```

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `text` | string | — | Sentence to translate |
| `spoken` | string | `"en"` | Source spoken language code |
| `signed` | string | `"ase"` | Target sign language code (`ins` = ISL, `ase` = ASL) |

**Response:** Raw binary `application/octet-stream` (`.pose` format)

**Error response:**
```json
{ "detail": "Cloud Function returned 403" }
```

### `GET /`
Serves `static/index.html` (input console) from memory.

### `GET /output`
Serves `static/output.html` (output display) from memory.

### `GET /static/*`
Serves static assets (pose-viewer JS bundle).

---

## Upgrading to Real Speech Input

The `SentenceDetector` class in `index.html` is deliberately standalone. To replace the textarea with a live microphone:

```javascript
// In index.html — replace the textarea input section with:
const recognition = new webkitSpeechRecognition();
recognition.continuous = true;
recognition.interimResults = false;
recognition.lang = spokenSel.value;

let accumBuffer = '';

recognition.onresult = (event) => {
    const transcript = event.results[event.results.length - 1][0].transcript;
    accumBuffer += ' ' + transcript;
    detector.feed(accumBuffer);
};

recognition.start();
```

Everything else — the `SentenceDetector`, IndexedDB caching, BroadcastChannel relay, and output queue — works identically.

---

## Supported Languages

### Spoken (source)
| Code | Language |
|------|----------|
| `en` | English |
| `ml` | Malayalam |

*(The sign-mt API supports more — add `<option>` tags to the selector in `index.html`.)*

### Signed (output)
| Code | Sign Language |
|------|--------------|
| `ins` | Indian Sign Language (ISL) |
| `ase` | American Sign Language (ASL) |

---

## Performance Notes

On a typical connection, the latency breakdown for the first translation of a sentence is:

| Step | Time |
|------|------|
| Sentence boundary detected → fetch starts | < 1 ms |
| Cloud Function response (network) | ~1–3 s |
| IndexedDB write | < 5 ms |
| BroadcastChannel delivery to output tab | < 1 ms |
| IndexedDB read + Blob URL creation | < 5 ms |
| pose-viewer load + render start | ~200 ms |
| **Total (first time)** | **~1.5–4 s** |

For any sentence already in the IndexedDB cache (same session or previous session):

| Step | Time |
|------|------|
| IndexedDB hit | < 5 ms |
| Blob URL + render start | < 200 ms |
| **Total (cached)** | **< 250 ms** |

---

## Project Background

This project was built as an accessibility tool to demonstrate real-time sign language interpretation. The architecture evolved through several iterations:

1. **v1** — Python + WebSocket relay + base64 encoding + disk cache
2. **v2** — Optimized Python: LRU cache, no base64 (file URLs), BroadcastChannel, self-hosted pose-viewer
3. **v3 (current)** — Minimal Python proxy only; all intelligence moved to the browser: IndexedDB cache, BroadcastChannel IPC, Blob URLs, auto-sentence detection, playback queue

---

## License

MIT — free to use, modify, and distribute.
