import csv
import json
from pathlib import Path

import pytest

from nbacondensed import free_throws as ft
from nbacondensed.analyze import load_part
from nbacondensed.segments import MIN_GAP
from nbacondensed.timeline import timeline

ROOT = Path(__file__).parent.parent
LABELS = Path(__file__).parent / "fixtures" / "labels" / "stops.csv"
FREE_THROWS = "штрафные"


def labeled_games():
    rows = list(csv.DictReader(LABELS.open()))
    for game in sorted({r["матч"] for r in rows}):
        media = sorted((ROOT / "games").glob(f"*{game.replace('@', ' @ ')}*.mkv"))
        if media:
            yield game, media[0], [r for r in rows if r["матч"] == game]


GAMES = list(labeled_games())


def cached_numbers(media: Path, times: list[float]) -> list[list[ft.Number]]:
    """Числа кадров — в cache/ (там же, где кеш чтений; не публикуется): подбор порогов без повторного распознавания."""
    path = ROOT / "cache" / f"{media.stem}.ft-numbers.json"
    cache = json.loads(path.read_text()) if path.exists() else {}
    missing = [t for t in times if f"{t:.1f}" not in cache]
    if missing:
        for t, nums in zip(missing, ft.read_numbers(str(media), missing)):
            cache[f"{t:.1f}"] = nums
        path.write_text(json.dumps(cache))
    return [[tuple(n) for n in cache[f"{t:.1f}"]] for t in times]


@pytest.mark.skipif(not GAMES, reason="нет записей размеченных матчей в games/")
def test_free_throws_against_labels():
    hits = misses = false = 0
    for game, media, rows in GAMES:
        cache = Path(__file__).parent / "fixtures" / "readings" / f"{media.stem}.readings.csv"
        cands = ft.candidates(timeline(load_part(cache)[1]), MIN_GAP)
        found = {round(s.start) for s in ft.pick(cands, cached_numbers(media, ft.frame_times(cands)))}
        g_hits = g_misses = g_false = 0
        for r in rows:
            got = any(abs(round(float(r["начало"])) - f) <= 1 for f in found)
            if r["метка"] == FREE_THROWS:
                g_hits, g_misses = g_hits + got, g_misses + (not got)
            elif got and r["метка"] != "неясно":
                g_false += 1
        print(f"\n{game} {rows[0]['канал']}: found {g_hits}, missed {g_misses}, false {g_false}")
        hits, misses, false = hits + g_hits, misses + g_misses, false + g_false
    precision, recall = hits / max(1, hits + false), hits / max(1, hits + misses)
    print(f"\ntotal: precision {precision:.0%}, recall {recall:.0%}")
    # цель была 80 % полноты; 06.11 достигнуто 77 % при точности 91 %, ниже — регрессия
    assert precision >= 0.9 and recall >= 0.75
