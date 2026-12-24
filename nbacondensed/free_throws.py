import os
import re
from multiprocessing import get_context
from pathlib import Path

import numpy as np

from nbacondensed import analyze as an
from nbacondensed.frames import read_frames
from nbacondensed.ocr import Text
from nbacondensed.stops import Stop, stops

EARLY = (2.0, 5.0)        # секунды от начала остановки: счёт до бросков
# секунды до конца остановки: счёт после бросков. Минус — уже после: часы пускают сразу после последнего броска,
# а табло добавляет очко на пару секунд позже
LATE = (2.0, -3.0, -6.0)
SPOT_PX = 15
SCORE_MIN = 50    # к концу матча счёт команды больше 50; фолы, часы атаки, тайм-ауты — меньше
MONOTONE = 0.9
MIN_SEEN = 0.3
MAX_GAIN = 4      # штрафные после трёхочкового с фолом: +3 и +1
MAX_JUMP = 10     # между соседними кадрами счёт команды обычно вырастает не больше чем на 10
FT_MIN, FT_MAX = 30.0, 130.0

_NUM = re.compile(r"(?<!\d)\d{1,3}(?!\d)")

Number = tuple[float, float, int, int]  # x, y, номер числа в надписи, значение
Spot = tuple[float, float, int]


def numbers(texts: list[Text]) -> list[Number]:
    """Целые числа нижней полосы; надписи с часами, долями и процентами не берём."""
    out = []
    for t in texts:
        if any(c in t.text for c in ":.%"):
            continue
        for i, m in enumerate(_NUM.findall(t.text)):
            out.append((t.cx, t.cy, i, int(m)))
    return out


def _find(nums: list[Number], spot: Spot) -> int | None:
    x, y, i = spot
    for nx, ny, ni, v in nums:
        if ni == i and abs(nx - x) <= SPOT_PX and abs(ny - y) <= SPOT_PX:
            return v
    return None


def score_spots(samples: list[list[Number]]) -> list[Spot]:
    """Места счёта на табло: число, которое за матч только растёт и доходит до SCORE_MIN."""
    spots: list[Spot] = []
    for nums in samples:
        for x, y, i, _ in nums:
            if not any(si == i and abs(sx - x) <= SPOT_PX and abs(sy - y) <= SPOT_PX for sx, sy, si in spots):
                spots.append((x, y, i))
    out = []
    for spot in spots:
        series = [v for v in (_find(nums, spot) for nums in samples) if v is not None]
        if len(series) < max(5, MIN_SEEN * len(samples)) or max(series) < SCORE_MIN:
            continue
        rising = sum(b >= a for a, b in zip(series, series[1:]))
        if rising >= MONOTONE * (len(series) - 1):
            out.append(spot)
    return out


def clean(samples: list[list[Number]], spots: list[Spot]) -> list[list[int | None]]:
    """Счёт по кадрам на каждом месте; чтение, выпавшее из растущего ряда («6» вместо 96), — None.

    Выпавшее значение, прочитанное дважды подряд, принимается: значит, ряд сбился раньше."""
    last: list[int | None] = [None] * len(spots)
    pending: list[int | None] = [None] * len(spots)
    out = []
    for nums in samples:
        row = []
        for j, spot in enumerate(spots):
            v = _find(nums, spot)
            if v is not None and last[j] is not None and not last[j] <= v <= last[j] + MAX_JUMP:
                v, pending[j] = (v, None) if v == pending[j] else (None, v)
            elif v is not None:
                pending[j] = None
            if v is not None:
                last[j] = v
            row.append(v)
        out.append(row)
    return out


def scored(early: list[list[int | None]], late: list[list[int | None]]) -> bool:
    """Счёт на одном из мест вырос на 1–MAX_GAIN между кадрами до и после бросков."""
    for j in range(len(early[0]) if early else 0):
        before = [row[j] for row in early if row[j] is not None]
        after = [row[j] for row in late if row[j] is not None]
        if before and after and 1 <= max(after) - min(before) <= MAX_GAIN:
            return True
    return False


def stop_frames(s: Stop) -> tuple[list[float], list[float]] | None:
    if s.length < max(EARLY) + max(LATE) + 1:
        return None
    return [s.start + d for d in EARLY], [s.start + s.length - d for d in LATE]


def candidates(rs, min_gap: float) -> list[tuple[Stop, tuple[list[float], list[float]]]]:
    return [(s, ts) for s in stops(rs, min_gap) if (ts := stop_frames(s)) is not None]


def frame_times(cands) -> list[float]:
    return [t for _, (early, late) in cands for t in early + late]


def read_numbers(media: str, times: list[float]) -> list[list[Number]]:
    if not times:
        return []

    def frames():
        for t in times:
            frame = next(read_frames(media, fps=1, start=t, duration=1.5), None)
            yield frame[1] if frame is not None else np.zeros((540, 960, 3), np.uint8)

    with get_context("spawn").Pool(min(an.WORKERS, os.cpu_count() or 1), initializer=an._init) as pool:
        return [numbers(texts) for texts in pool.imap(an._texts, frames(), chunksize=4)]


def pick(cands, nums: list[list[Number]]) -> list[Stop]:
    """nums — числа кадров frame_times(cands) по порядку."""
    vals = clean(nums, score_spots(nums))
    out, k = [], 0
    for s, (early, late) in cands:
        e, l = vals[k:k + len(early)], vals[k + len(early):k + len(early) + len(late)]
        k += len(early) + len(late)
        if FT_MIN <= s.length <= FT_MAX and scored(e, l):
            out.append(s)
    return out


def free_throw_stops(media: str, rs, min_gap: float, cache: Path) -> list[Stop]:
    """Остановки со штрафными: длина FT_MIN–FT_MAX и счёт вырос за время остановки.

    Счёт не печатается и не хранится; в cache — только начала найденных остановок, повторный запуск их не ищет."""
    if cache.exists():
        starts = set(cache.read_text().split())
        return [s for s in stops(rs, min_gap) if f"{s.start:.1f}" in starts]
    print("  looking for free throws (reads the scoreboard, a few minutes)…", flush=True)
    cands = candidates(rs, min_gap)
    kept = pick(cands, read_numbers(media, frame_times(cands)))
    cache.write_text("".join(f"{s.start:.1f}\n" for s in kept))
    return kept
