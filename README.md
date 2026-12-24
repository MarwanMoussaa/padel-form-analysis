# padel-form-analysis

Computer vision analysis of padel technique from training clips and full matches.

Upload a clip or a match, choose what to analyse, and get every form fix that matters, ordered from most to least important, with side-by-side comparison and a history of your form over time.

**Status:** the app's first pages work with real uploads and with sample data. The form checks for the forehand, backhand and bandeja are built, but not yet connected to a tracker, so an uploaded video is saved and waits.

## Layout

| Folder | Purpose |
|---|---|
| `web/` | Web app (React, TypeScript, Vite) |
| `backend/` | API (Python, FastAPI) |
| `ml/` | Tracking, shot detection, training and accuracy checks |
| `docs/` | How the parts fit together, decisions and the licence log |
| `scripts/` | Windows setup and check scripts |
| `videos/`, `data/`, `models/` | Local footage, datasets and weights. Never committed |
| `.tools/` | Local Python, Node, ffmpeg and download caches. Never committed |

## Working on it (Windows PowerShell)

If Windows says that running scripts is disabled, allow them in the current window first:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

Load the project tools into the current window. This changes nothing outside it:

```powershell
. .\scripts\env.ps1
```

Install or update dependencies:

```powershell
.\scripts\install.ps1
```

The tracker is installed separately, because it needs an NVIDIA GPU and about 3 GB. See [ml/README.md](ml/README.md).

Run the tests and builds:

```powershell
.\scripts\check.ps1
```

Start the app. It opens in the browser, and Ctrl+C stops it:

```powershell
.\scripts\start.ps1
```

With no videos yet, the welcome page offers sample data, so you can try every page without a video. The samples show made-up players, or real ones if `data/samples` holds their footage. To make that footage, download [PadelTracker100](https://zenodo.org/records/14653706) and run this from the `backend` folder. Read [the licence log](docs/licences.md) first, because the video is only for private use:

```powershell
.\.venv\Scripts\python reference\sample_footage.py path\to\labels path\to\2022_BCN_FinalF_1.mp4
```

After changing the backend's routes or `schemas.py`, update the web app's types:

```powershell
.\scripts\types.ps1
```

After changing a form rule or adding professional shots, calculate the good ranges again from the `backend` folder:

```powershell
.\.venv\Scripts\python -m app.form.ranges
```

After changing `backend/app/models.py`, add a migration from the `backend` folder. The app applies it at the next start:

```powershell
.\.venv\Scripts\alembic revision --autogenerate -m "what changed"
```

Uploaded videos and the database are kept in `data/app`. Set `PADEL_DATA_DIR` to keep them somewhere else, or `PADEL_DATABASE_URL` to use PostgreSQL.

A new machine needs Python 3.13, Node 26 and ffmpeg unpacked into `.tools\python`, `.tools\node` and `.tools\ffmpeg`.
