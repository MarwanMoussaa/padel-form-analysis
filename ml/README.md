# ml

Finds the players, their bodies and the ball in a video, and writes one file the form checks read (`backend/app/tracks.py`).

| Folder | What it does |
|---|---|
| `tracker/` | The tracker itself. Only models that may be released, except for the ball weights |
| `accuracy/` | Checks body points against motion sensors, and draws tracks over a video |
| `training/` | Trains the ball finder |
| `compare/` | RTMPose, for private comparisons only. `tracker/` never uses it |
| `tests/` | Tests that need no video. The ball tests need PyTorch |

Videos, datasets and weights stay in `../videos`, `../data` and `../models`, which are never committed. Log each licence in `../docs/licences.md` first.

## Running it (Windows PowerShell)

Install it once. It needs an NVIDIA GPU, and downloads about 3 GB:

```powershell
.\scripts\install-tracker.ps1
```

Track a video, from the `ml` folder:

```powershell
.\.venv\Scripts\python -m tracker.run video.mp4 court.json tracks.npz --ball ..\models\tracknetv3\weights.pt
```

`court.json` names at least six marked points of the court and their pixels. Eight or more also correct the lens. The names are in `tracker/court.py`:

```json
{ "near_service_left": [320, 723], "net_left_top": [644, 573] }
```

Draw the result over the video:

```powershell
.\.venv\Scripts\python -m accuracy.look video.mp4 tracks.npz drawn.mp4
```

How it works, and how accurate it is, is in [tracking.md](../docs/tracking.md).

## Memory

Windows counts GPU memory against the computer's own. On the development laptop (16 GB, with a page file that can't grow because C: is full), tracking and training must not run at the same time, and training only fits two windows of frames per step.
