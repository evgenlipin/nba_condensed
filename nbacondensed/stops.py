import csv
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from nbacondensed.joints import frame_at, label
from nbacondensed.timeline import Run

PER_SHEET = 6


@dataclass
class Stop:
    """Остановка часов, которая вырезается: часы встали на clock и стояли length секунд."""
    start: float
    length: float
    period: int
    clock: float


def stops(rs: list[Run], min_gap: float) -> list[Stop]:
    return [Stop(a.end, b.start - a.end, a.period, a.v_end) for a, b in zip(rs, rs[1:]) if b.start - a.end >= min_gap]


def stop_times(s: Stop) -> tuple[float, float, float]:
    """Кадры через ~3 с после начала, в середине и за ~5 с до конца."""
    mid = s.start + s.length / 2
    return min(s.start + 3, mid), mid, max(s.start + s.length - 5, mid)


def clock_text(v: float) -> str:
    m, sec = divmod(v, 60)
    return f"{int(m)}:{sec:04.1f}" if v < 60 else f"{int(m)}:{int(sec):02d}"


def stops_sheets(media: str, rs: list[Run], n: int, min_gap: float, out_dir: Path, stem: str) -> list[Path]:
    """Все остановки — в <stem>.stops.csv; n из них, равномерно по матчу, — листы кадров по PER_SHEET остановок."""
    all_stops = stops(rs, min_gap)
    with (out_dir / f"{stem}.stops.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["n", "start", "length", "period", "clock"])
        w.writerows([i + 1, f"{s.start:.1f}", f"{s.length:.1f}", s.period, s.clock] for i, s in enumerate(all_stops))
    step = max(1, len(all_stops) // n) if n else 1
    picked = list(enumerate(all_stops, 1))[::step][:n]
    paths = []
    for k in range(0, len(picked), PER_SHEET):
        rows = []
        for i, s in picked[k:k + PER_SHEET]:
            head = f"#{i} P{s.period} {clock_text(s.clock)} len={s.length:.0f}s"
            rows.append(np.hstack([label(frame_at(media, t), f"{head} t={t:.0f}") for t in stop_times(s)]))
        path = out_dir / f"{stem}.stops-{k // PER_SHEET + 1:02d}.jpg"
        cv2.imwrite(str(path), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
        paths.append(path)
    return paths
