# padel-form-analysis

Computer vision analysis of padel technique from training clips and full matches.

Upload a clip or a match, choose what to analyse, and get every form fix that matters, ordered from most to least important, with side-by-side comparison and a history of your form over time.

**Status:** project structure only. No video analysis is implemented yet.

## Layout

| Folder | Purpose |
|---|---|
| `web/` | Web app (React, TypeScript, Vite) |
| `backend/` | API (Python, FastAPI) |
| `ml/` | Tracking, shot detection, training and accuracy checks |
| `docs/` | Decisions and the licence log |
| `scripts/` | Windows setup and check scripts |
| `videos/`, `data/`, `models/` | Local footage, datasets and weights. Never committed |
| `.tools/` | Local Python, Node, ffmpeg and download caches. Never committed |

## Working on it (Windows PowerShell)

Load the project tools into the current window. This changes nothing outside it:

```powershell
. .\scripts\env.ps1
```

Install or update dependencies:

```powershell
.\scripts\install.ps1
```

Run the tests and builds:

```powershell
.\scripts\check.ps1
```

Start the API and the web app in two windows, each after loading `env.ps1`:

```powershell
backend\.venv\Scripts\python -m uvicorn app.main:app --reload --app-dir backend
```

```powershell
npm --prefix web run dev
```

Then open http://localhost:5173.

A new machine needs Python 3.13, Node 26 and ffmpeg unpacked into `.tools\python`, `.tools\node` and `.tools\ffmpeg`.
