# 🤟 ISL Live Interpreter

A real-time **spoken language → Indian Sign Language (ISL)** interpreter. Type text, and the app fetches and plays the corresponding sign language animation on a connected display.

If a sign is not available in ISL, it automatically falls back to **ASL (American Sign Language)**.

---

## Setup

**Requirements:** Python 3.12+

```bash
# 1. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt
```

---

## Running

```bash
source venv/bin/activate
python3 app.py
```

The server starts at **http://0.0.0.0:8001** with auto-reload enabled. (Port has been moved to `8001` to prevent conflicts with the local backend API server running on port `8000`).

---

## Pages

| Page | URL | Purpose |
|------|-----|---------|
| Input Console | http://127.0.0.1:8001/ | Type text to translate |
| Output Display | http://127.0.0.1:8001/output | Shows the sign language animation |

Open both in separate browser tabs. On a presentation setup, move the output tab to a second screen or projector.

---

## How It Works

1. Type a word or sentence in the **Input Console**.
2. **Instant/Single-Word Translation**: Single words now trigger automatically through the **Send** button, a 2-second debounce timeout, or punctuation boundaries (minimum word limit reduced to 1).
3. The server fetches a `.pose` animation from either the Google Cloud Function API or a local API server (configurable).
4. If the sign isn't available in ISL, it falls back to ASL automatically.
5. The **Output Display** plays the animation with a live caption.

---

## API Target Switching (Testing Mode)

By default, the server is configured to query a **local API server** for testing purposes. You can toggle between Google Cloud and your local API:

* **Local API Server:** `http://127.0.0.1:8000/spoken_text_to_signed_pose`
* **Google Cloud Function:** `https://us-central1-sign-mt.cloudfunctions.net/spoken_text_to_signed_pose`

### Configuration Methods

1. **Environment Variable:**
   * Run with `USE_LOCAL_API=false` to query the Cloud Function:
     ```bash
     USE_LOCAL_API=false python3 app.py
     ```
2. **Direct Edit in `app.py`**:
   * Change `USE_LOCAL_API` directly at the top of [app.py](file:///Users/nivin/Desktop/Inclucode/python-sign-translate/app.py):
     ```python
     USE_LOCAL_API = os.getenv("USE_LOCAL_API", "true").lower() in ("true", "1", "yes") # 'true' for local, 'false' for Cloud
     ```

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | Python 3.12, FastAPI, uvicorn, httpx |
| Frontend | Vanilla HTML + CSS + JavaScript |
| Sign rendering | `pose-viewer` web component (self-hosted) |
| Pose data | Local backend API / sign-mt Cloud Function |

---

## License

MIT
