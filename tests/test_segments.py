from nbacondensed.segments import segments
from nbacondensed.timeline import Run


def run(s, e):
    return Run(s, e, 0, 0)


def test_padding():
    assert segments([run(100, 130)], 1000, pad_before=3, pad_after=2) == [(97.0, 132.0)]


def test_short_stop_not_cut():
    assert segments([run(100, 130), run(134, 160)], 1000, 3, 2, min_gap=6) == [(97.0, 162.0)]


def test_long_stop_cut():
    assert segments([run(100, 130), run(200, 230)], 1000, 3, 2, 6) == [(97.0, 132.0), (197.0, 232.0)]


def test_overlapping_padding_merges():
    assert segments([run(100, 130), run(137, 160)], 1000, 5, 3, 6) == [(95.0, 163.0)]


def test_clamped_to_file():
    assert segments([run(1, 10), run(990, 999)], 1000, 3, 2, 6) == [(0.0, 12.0), (987.0, 1000.0)]
