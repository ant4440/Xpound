import sys
from pathlib import Path

# Allow running from the repo root without installing the backend package.
BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import flet as ft

from controllers import XpoundController
from models import DraftModel
from views import XpoundView


def main(page: ft.Page) -> None:
    model = DraftModel()
    view = XpoundView(page, max_length=model.MAX_LENGTH)
    XpoundController(model=model, view=view)


if __name__ == "__main__":
    ft.run(main)
