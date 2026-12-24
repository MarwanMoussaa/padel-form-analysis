"""Finds the players, their bodies and the ball in a padel video."""

import os
from pathlib import Path

# RF-DETR would otherwise keep its weights in the user folder on C:
os.environ.setdefault("RF_HOME", str(Path(__file__).parents[2] / "models" / "rfdetr"))
