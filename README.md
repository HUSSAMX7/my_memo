# ATHAR — Personal Memory Map

ATHAR is a local-first, single-user archive for meaningful memories. You talk to an assistant, optionally attach a photo or PDF, and explore a connected map:

**Year → Month → Day → Memory**

SQLite is the source of truth. The assistant uses OpenAI when `OPENAI_API_KEY` is set. Hermes remains an optional fallback.

## Requirements

- Python 3.11+
- Node.js 20+
- Optional: [Hermes Agent](https://hermesagent.com/) with a vision-capable model

This machine was inspected with Hermes Agent v1.1.2. The app does not install Hermes or store credentials for you.

## Setup

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd frontend
npm install
cd ..
copy .env.example .env
```

Put your OpenAI key in `.env` as `OPENAI_API_KEY`. The key stays on the server. Restart the API after changing `.env`.

Voice input in the Assistant uses OpenAI **`gpt-transcribe`** (`OPENAI_TRANSCRIBE_MODEL`, default `gpt-transcribe`). About **$0.0045 per minute** of audio.

## Run

Terminal 1 — API (loopback only):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Terminal 2 — UI:

```powershell
cd frontend
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173).

On first start with an empty database, ATHAR loads labeled demo memories for 2026. Use **Remove demo data** in the banner to delete them. Demo photos are generated placeholders, not personal photographs.

To serve the built UI from FastAPI:

```powershell
cd frontend
npm run build
cd ..
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000).

Do not expose this unauthenticated app beyond loopback.

## Hermes setup

ATHAR proxies chat to Hermes on the server. The browser never receives `HERMES_API_KEY`.

Official references:

- [API server](https://hermesagent.com/docs/user-guide/features/api-server)
- [Programmatic integration](https://hermesagent.com/docs/developer-guide/programmatic-integration)
- [MCP](https://hermesagent.com/docs/user-guide/features/mcp)

1. Create a dedicated profile:

```powershell
hermes profile create athar --no-skills
```

2. Enable the API server in that profile's `.env` (Windows default profile home is typically `%USERPROFILE%\AppData\Local\hermes\profiles\athar\.env`):

```
API_SERVER_ENABLED=true
API_SERVER_HOST=127.0.0.1
API_SERVER_PORT=8642
API_SERVER_KEY=change-me-local-dev
```

3. Put the same key in ATHAR's `.env`:

```
HERMES_BASE_URL=http://127.0.0.1:8642/v1
HERMES_API_KEY=change-me-local-dev
HERMES_MODEL=hermes-agent
APP_TIMEZONE=Asia/Riyadh
DATA_DIR=./data
```

4. Add the memory MCP server to the `athar` profile. Use absolute paths. A copyable example is in [`hermes/config.example.yaml`](hermes/config.example.yaml).

```yaml
mcp_servers:
  athar-memory:
    command: "D:\\python\\my_memo\\.venv\\Scripts\\python.exe"
    args:
      - "D:\\python\\my_memo\\backend\\mcp_server.py"
    env:
      DATA_DIR: "D:\\python\\my_memo\\data"
      ATHAR_DB_PATH: "D:\\python\\my_memo\\data\\athar.db"
      ATHAR_MEDIA_DIR: "D:\\python\\my_memo\\data\\media"
      APP_TIMEZONE: "Asia/Riyadh"
    tools:
      include:
        - create_memory
        - search_memories
        - get_memory
        - update_memory
```

5. Restrict the profile to those MCP tools. Disable unrelated built-in toolsets for the API server platform:

```powershell
hermes -p athar tools disable terminal
hermes -p athar tools disable file
hermes -p athar tools disable web
```

6. Copy the versioned skill into the profile skills folder:

```powershell
mkdir "$env:USERPROFILE\AppData\Local\hermes\profiles\athar\skills\athar-memory-assistant"
copy .\hermes\athar-memory-assistant.SKILL.md "$env:USERPROFILE\AppData\Local\hermes\profiles\athar\skills\athar-memory-assistant\SKILL.md"
```

The same instructions also live in [`prompts/athar-memory-assistant.v1.md`](prompts/athar-memory-assistant.v1.md) and are sent by FastAPI on every chat turn.

7. Start Hermes, then ATHAR:

```powershell
hermes -p athar gateway
```

If Hermes is not configured or not running, the Assistant page shows the real connection status and does not simulate a reply. A small manual save form is available as a fallback.

## What gets stored

- Database: `data/athar.db` (WAL, foreign keys on)
- Original photos, PDFs, and derived page previews: `data/media/`
- PDF pages are converted to images so the map, archive, and assistant can show them
- File bytes are never stored in SQLite

## Backup and restore

Stop ATHAR first so SQLite is idle.

Backup:

```powershell
mkdir backup
copy data\athar.db backup\
copy data\athar.db-wal backup\ 2>$null
copy data\athar.db-shm backup\ 2>$null
xcopy data\media backup\media\ /E /I
```

Restore:

```powershell
copy backup\athar.db data\
copy backup\athar.db-wal data\ 2>$null
copy backup\athar.db-shm data\ 2>$null
xcopy backup\media data\media\ /E /I
```

Keep the database and media directory together. Restoring only one of them will leave missing photos or orphan files.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
cd frontend
npm run build
```

Automated chat tests use `HERMES_TEST_DOUBLE=1`. That double is for tests only. It is not a substitute for a live Hermes save.

### Live Hermes verification

After Hermes is configured and `GET /api/status` reports `"mode": "live"`:

1. Open Assistant.
2. Attach a photo and send a clear save request, for example: `I passed my PMP exam today. I'm proud of it.`
3. Confirm the card appears only after the memory exists in Archive and on the December map if that is the event date.
4. Restart the API and confirm the memory and original photo are still there.

## Out of scope for v1

Voice, Telegram, summaries, AI-generated images, embeddings, and multiple users.
