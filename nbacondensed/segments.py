from nbacondensed.timeline import Run

PAD_BEFORE = 3.0
PAD_AFTER = 2.0
MIN_GAP = 6.0


def segments(rs: list[Run], duration: float, pad_before: float = PAD_BEFORE, pad_after: float = PAD_AFTER,
             min_gap: float = MIN_GAP) -> list[tuple[float, float]]:
    """Отрезки файла для просмотра: остановки короче min_gap не режем, к краям — запас."""
    merged: list[list[float]] = []
    for r in sorted(rs, key=lambda r: r.start):
        if merged and r.start - merged[-1][1] < min_gap:
            merged[-1][1] = max(merged[-1][1], r.end)
        else:
            merged.append([r.start, r.end])
    out: list[list[float]] = []
    for start, end in merged:
        start, end = max(0.0, start - pad_before), min(duration, end + pad_after)
        if out and start <= out[-1][1]:
            out[-1][1] = max(out[-1][1], end)
        else:
            out.append([start, end])
    return [(round(s, 3), round(e, 3)) for s, e in out]
