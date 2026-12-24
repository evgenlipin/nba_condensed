from nbacondensed.ocr import Text, is_mss, parse_clock

CLUSTER_PX = 20
MIN_HITS = 5
PAD_X = 4
PAD_Y = 3


def clock_box(texts_per_frame: list[list[Text]]) -> tuple[int, int, int, int] | None:
    """Область часов: место, где чаще всего стоит надпись вида «M:SS».

    Часы атаки (`:24`, `21`) и табло других матчей формата «M:SS» не дают или мелькают реже."""
    hits = [t for texts in texts_per_frame for t in texts if is_mss(t.text) and parse_clock(t.text) is not None]
    clusters: list[list[Text]] = []
    for t in hits:
        for c in clusters:
            if abs(c[0].cx - t.cx) <= CLUSTER_PX and abs(c[0].cy - t.cy) <= CLUSTER_PX:
                c.append(t)
                break
        else:
            clusters.append([t])
    if not clusters:
        return None
    best = max(clusters, key=len)
    if len(best) < MIN_HITS:
        return None
    return (max(0, min(t.x0 for t in best) - PAD_X), max(0, min(t.y0 for t in best) - PAD_Y),
            max(t.x1 for t in best) + PAD_X, max(t.y1 for t in best) + PAD_Y)
