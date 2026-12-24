from pathlib import Path

import pytest

from nbacondensed.analyze import load_part
from nbacondensed.report import DEVIATION_OK, breaks, report
from nbacondensed.timeline import timeline

CACHES = sorted((Path(__file__).parent / "fixtures" / "readings").glob("*.readings.csv"))


@pytest.mark.parametrize("cache", CACHES, ids=lambda p: p.name.removesuffix(".readings.csv"))
def test_cached_game_timeline(cache):
    rs = timeline(load_part(cache)[1])
    rep = report(rs, [])
    print(f"\n{cache.name}: периодов {rep.periods}, часы шли {rep.running:.0f} с, {rep.deviation:+.2%}")
    assert rep.periods >= 4
    assert abs(rep.deviation) <= DEVIATION_OK
    assert breaks(rs) == 0
