from pathlib import Path

import cv2
import numpy as np

from nbacondensed.frames import read_frames

TILE_W, TILE_H = 480, 270


def joint_times(segs: list[tuple[float, float]], n: int, pad_before: float) -> list[tuple[float, ...]]:
    """n склеек, равномерно по матчу: моменты четырёх кадров вокруг каждой."""
    cuts = list(zip(segs, segs[1:]))
    if not cuts:
        return []
    step = max(1, len(cuts) // n)
    out = []
    for (s0, e0), (s1, e1) in cuts[::step][:n]:
        out.append((e0 - 0.5, (e0 + s1) / 2, s1 + 0.3, min(e1, s1 + pad_before + 1)))
    return out


def frame_at(media: str, t: float) -> np.ndarray:
    frame = next(read_frames(media, fps=2, start=t, duration=0.6), None)
    if frame is None:
        return np.zeros((TILE_H, TILE_W, 3), np.uint8)
    return cv2.resize(frame[1], (TILE_W, TILE_H))


def label(img: np.ndarray, text: str) -> np.ndarray:
    cv2.rectangle(img, (0, 0), (TILE_W, 22), (0, 0, 0), -1)
    cv2.putText(img, text, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    return img


def joints_sheet(media: str, segs: list[tuple[float, float]], n: int, pad_before: float, out: Path) -> int:
    rows = []
    for i, times in enumerate(joint_times(segs, n, pad_before)):
        # cv2 не рисует кириллицу — подписи латиницей
        tiles = [label(frame_at(media, t), f"#{i + 1} {name} t={t:.1f}")
                 for t, name in zip(times, ("end", "cut", "start", "+1s"))]
        rows.append(np.hstack(tiles))
    if rows:
        cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return len(rows)
