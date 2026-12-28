import csv
import re

import numpy as np
import pytest

from nbacondensed.analyze import analyze, read_clock
from tests.conftest import FIXTURES

CLIP = str(FIXTURES / "espn_8s.mkv")
ESPN_BOX = (605, 476, 690, 503)


def test_resume_after_interrupt(tmp_path, capsys):
    cache = tmp_path / "clip.readings.csv"
    with cache.with_suffix(".part").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["# box", *ESPN_BOX])
        w.writerows([["0.000", ""], ["0.500", ""], ["1.000", ""]])
        f.write("1.5")  # недописанная строка — как при обрыве
    readings = analyze(CLIP, cache)
    times = [r.t for r in readings]
    assert times[:4] == [0.0, 0.5, 1.0, 1.5]
    assert times == sorted(set(times))
    assert cache.exists() and not cache.with_suffix(".part").exists()
    assert any(r.value is not None for r in readings[3:])
    output = capsys.readouterr().out
    assert "reading the clock from " in output and "safe to interrupt" in output
    assert not re.search(r"\d+:\d\d", output) and "~" not in output


def test_unfinished_read_not_cached(tmp_path, monkeypatch):
    import nbacondensed.analyze as an
    monkeypatch.setattr(an, "read_frames", lambda *a, **k: iter(()))  # ffmpeg упал до первого кадра
    cache = tmp_path / "clip.readings.csv"
    cache.with_suffix(".part").write_text(f"# box,{','.join(map(str, ESPN_BOX))}\n0.000,\n")
    with pytest.raises(RuntimeError) as exc:
        analyze(CLIP, cache)
    assert "reading stopped at " in str(exc.value)
    assert not re.search(r"\d+:\d\d", str(exc.value))
    assert not cache.exists() and cache.with_suffix(".part").exists()


def test_progress_uses_percentages(tmp_path, monkeypatch, capsys):
    import nbacondensed.analyze as an
    frames = [(600.0, np.zeros((2, 2, 3))), (1200.0, np.zeros((2, 2, 3)))]
    monkeypatch.setattr(an, "read_frames", lambda *a, **k: iter(frames))
    monkeypatch.setattr(an, "_read", lambda crop: None)

    class Pool:
        def imap(self, fn, iterable, chunksize):
            return map(fn, iterable)

    read_clock("unused.mkv", (0, 0, 1, 1), Pool(), tmp_path / "readings.csv", total=1200.0)
    assert capsys.readouterr().out.splitlines() == ["  50%", "  100%"]


def test_cached_readings_reused(tmp_path):
    cache = tmp_path / "clip.readings.csv"
    cache.write_text("# box,1,2,3,4\n0.000,482.0\n")
    assert [(r.t, r.value) for r in analyze("missing.mkv", cache)] == [(0.0, 482.0)]
