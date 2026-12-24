# How the parts fit together

```
web app ──► backend (FastAPI) ──► data/app (videos, database)
                  ▲
                  │ Analysis
      form checks (backend/app/form)
                  ▲
                  │ tracks and shots
     ml: tracker and shot detection
```

## From video to report

1. The web app creates a session with `POST /api/sessions`: what the video is, where the camera and the player are, and what to analyse.
2. It sends the file with `PUT /api/sessions/{id}/video`. The backend saves it, reads its size, frame rate and length, and marks the session `queued`.
3. **Still to build:** the engine picks up queued sessions, oldest first, and marks each one `processing`. The tracker runs by hand for now, see [tracking.md](tracking.md).
4. The engine hands an `Analysis` to `save_analysis` in `backend/app/results.py`, which marks the session `ready`.
5. The pages show it. They check a waiting session every 10 seconds.

## What the engine must produce

`Analysis` in `backend/app/schemas.py` is checked when it is created. The parts that are easy to get wrong:

- **Positions in the picture** are fractions of the frame, from the top left.
- **A track** covers one shot from backswing to follow-through. It has 17 COCO keypoints per frame, and `contact_frame` is the moment of contact. Two shots are compared by lining up that frame.
- **Units** are listed beside each `MeasureKey`.
- **`low` and `high`** are the good range for that player's shot. Leave them out where there is no right answer.
- **`certainty: not_sure`** is for anything the camera angle can't settle.
- **Fixes** are ordered from most to least important, and each lists the shots it was seen in. Leave out trivial ones.

`backend/app/samples.py` builds complete examples. Where `data/samples` holds footage, they show real players (`sample_footage.py`). Elsewhere they show made-up ones (`sample_motion.py`).

## Form checks

`build_analysis` in `backend/app/form/report.py` turns the tracker's file (`backend/app/tracks.py`) and a list of shots into an `Analysis`:

| File | What it does |
|---|---|
| `measure.py` | Measures one shot in metres, and says which measurements were clear |
| `rules.py` | The rules per shot in order of importance, the tips, and when to suggest a fix |
| `ranges.py`, `ranges.json` | The good ranges, calculated from `backend/reference/pro_shots.csv` |
| `report.py` | Finds the faults that repeat, orders them, and builds the report |

Shot detection must give each shot's frame of contact, its type, and the frame in which the ball first lands after it. Where it lands gives the ball's direction.

The rules, their sources and what is still uncertain are in [form-rules.md](form-rules.md).

## Pages

| Address | Page |
|---|---|
| `/` | The welcome page: what the app does, and four ways in |
| `/new` | Three steps, one at a time: the video, you on the court, and what to analyse |
| `/sessions` | Your videos, newest first |
| `/sessions/{id}` | One video's report: the player and shot timeline, beside every fix in order, the shot list or the court positions |
| `/sessions/{id}/shots/{n}` | One shot: body and ball measurements against their good range |
| `/compare` | Two shots side by side or on top of each other, and what got better, worse or stayed the same |
| `/history` | Your progress: the share in the good range and each measurement over time, per shot type |

The code and the API say "session" for a video together with its details and report. The pages always say "video".

Colours, type and layout rules are in [design.md](design.md).

## Towards the mobile app

The backend does all the analysis and storage, so a mobile app is another client of the same API. `web/src/core` holds the API client, types, names and skeleton maths without React or browser pages, ready to move into a shared package when the mobile app starts.
