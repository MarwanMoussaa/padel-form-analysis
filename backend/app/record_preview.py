"""Record the API's answers for the sample sessions, for the web preview that has no backend.

Usage: python -m app.record_preview path/to/responses.json
"""

import json
import os
import sys
import tempfile
from pathlib import Path


def record() -> dict[str, object]:
    from fastapi.testclient import TestClient

    from app.db import get_engine
    from app.main import app

    responses: dict[str, object] = {}
    with TestClient(app) as client:
        client.post("/api/samples").raise_for_status()

        def get(path: str):
            response = client.get(path)
            response.raise_for_status()
            responses[path] = response.json()
            return responses[path]

        for session in get("/api/sessions"):
            detail = get(f"/api/sessions/{session['id']}")
            for shot in detail["shots"]:
                get(f"/api/sessions/{session['id']}/shots/{shot['number']}")
        for count in get("/api/history")["shot_types"]:
            get(f"/api/history?shot_type={count['type']}")
    get_engine().dispose()
    return responses


if __name__ == "__main__":
    # A temporary data folder keeps real sessions out of the recording
    with tempfile.TemporaryDirectory() as folder:
        os.environ["PADEL_DATA_DIR"] = folder
        os.environ.pop("PADEL_DATABASE_URL", None)
        responses = record()
    Path(sys.argv[1]).write_text(json.dumps(responses, separators=(",", ":")), encoding="utf-8")
    print(f"Recorded {len(responses)} responses")
