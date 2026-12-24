import csv
import json
import os
import subprocess
from multiprocessing import get_context
from pathlib import Path

import numpy as np

from nbacondensed import frames
from nbacondensed.frames import read_frames
from nbacondensed.locate import clock_box
from nbacondensed.ocr import Ocr, parse_clock
from nbacondensed.report import fmt
from nbacondensed.timeline import Reading

LOCATE_SAMPLES = 50
FPS = 2.0
WORKERS = 12
SPEED_VAAPI = 10.0
SPEED_CPU = 3.0

_ocr: Ocr | None = None


def _init():
    global _ocr
    _ocr = Ocr(threads=1)


def _texts(frame):
    return _ocr.texts(frame)


def _read(crop):
    return parse_clock(_ocr.read(crop))


def duration(path: str) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
                         check=True, capture_output=True, text=True).stdout
    return float(json.loads(out)["format"]["duration"])


def sample_frames(path: str, dur: float, n: int = LOCATE_SAMPLES) -> list[np.ndarray]:
    frames = []
    for i in range(n):
        t = dur * (0.05 + 0.9 * i / max(1, n - 1))
        frame = next(read_frames(path, fps=1, start=t, duration=1.5), None)
        if frame is not None:
            frames.append(frame[1])
    return frames


def locate(path: str, dur: float, pool) -> tuple[int, int, int, int]:
    box = clock_box(pool.map(_texts, sample_frames(path, dur)))
    if box is None:
        raise RuntimeError("couldn't find the game clock in the bottom part of the frame — make sure the recording "
                           "shows a scoreboard with a running clock (like 8:02) at the bottom of the picture")
    return box


PROGRESS_EVERY = 600.0
MAX_TAIL = 5.0


def read_clock(path: str, box: tuple[int, int, int, int], pool, out: Path, fps: float = FPS,
               start: float = 0.0, total: float = 0.0) -> None:
    """Чтения дописываются в out по мере декодирования — оборванный прогон продолжается с места обрыва."""
    x0, y0, x1, y1 = box
    times: list[float] = []

    def crops():
        for t, frame in read_frames(path, fps=fps, start=start):
            times.append(t)
            yield frame[y0:y1, x0:x1].copy()

    next_report = start + PROGRESS_EVERY
    with out.open("a", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        for i, v in enumerate(pool.imap(_read, crops(), chunksize=16)):
            w.writerow([f"{times[i]:.3f}", "" if v is None else v])
            if i % 200 == 0:
                f.flush()
            if times[i] >= next_report:
                print(f"  {fmt(times[i])} of {fmt(total)}", flush=True)
                next_report += PROGRESS_EVERY
    # ffmpeg, упавший до первого кадра, не бросает исключения — недочитанное не должно стать готовым кешем
    last = times[-1] if times else start
    if total and total - last > MAX_TAIL:
        raise RuntimeError(f"reading stopped at {fmt(last)} of {fmt(total)} — run again, it will resume from there")


def load_part(path: Path) -> tuple[tuple[int, int, int, int], list[Reading]]:
    text = path.read_text()
    lines = text.splitlines()
    if not text.endswith("\n"):
        lines = lines[:-1]  # недописанная при обрыве строка
    box = tuple(int(x) for x in lines[0].split(",")[1:])
    readings = []
    for t, v in csv.reader(lines[1:]):
        readings.append(Reading(float(t), float(v) if v else None))
    return box, readings


def analyze(path: str, cache: Path, fps: float = FPS) -> list[Reading]:
    """Чтения часов по всему файлу; кешируются — повторный запуск не декодирует заново."""
    if cache.exists():
        return load_part(cache)[1]
    part = cache.with_suffix(".part")
    dur = duration(path)
    with get_context("spawn").Pool(min(WORKERS, os.cpu_count() or 1), initializer=_init) as pool:
        if part.exists():
            box, done = load_part(part)
        else:
            print("  looking for the game clock on screen…", flush=True)
            box, done = locate(path, dur, pool), []
        start = done[-1].t + 1 / fps if done else 0.0
        speed = SPEED_VAAPI if frames.uses_vaapi() else SPEED_CPU
        print(f"  reading the clock from {fmt(start)} of {fmt(dur)}, ~{(dur - start) / 60 / speed:.0f} min; "
              "safe to interrupt — it will resume from there", flush=True)
        # переписываем через временный файл: обрыв в эту секунду не должен стереть накопленное
        tmp = part.with_suffix(".tmp")
        with tmp.open("w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["# box", *box])
            w.writerows([f"{r.t:.3f}", "" if r.value is None else r.value] for r in done)
        tmp.replace(part)
        read_clock(path, box, pool, part, fps, start, dur)
    part.rename(cache)
    return load_part(cache)[1]
