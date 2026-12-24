from pathlib import Path

import cv2
import pytest

FIXTURES = Path(__file__).parent / "fixtures"
SHEETS = FIXTURES / "sheets"
TILE_W, TILE_H, COLS = 960, 540, 3


def sheet_tile(name: str, k: int):
    """k-й кадр (0..11) листа: 3 колонки × 4 ряда, кадр каждые 10 мин с 10-й минуты."""
    img = cv2.imread(str(SHEETS / f"{name}.jpg"))
    r, c = divmod(k, COLS)
    return img[r * TILE_H:(r + 1) * TILE_H, c * TILE_W:(c + 1) * TILE_W].copy()


@pytest.fixture(scope="session")
def ocr():
    from nbacondensed.ocr import Ocr
    return Ocr()
