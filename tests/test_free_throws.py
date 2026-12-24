from nbacondensed.free_throws import clean, free_throw_stops, numbers, score_spots, scored, stop_frames
from nbacondensed.ocr import Text
from nbacondensed.segments import segments
from nbacondensed.stops import Stop
from nbacondensed.timeline import Run


def t(x, text, y=500):
    return Text(x - 10, y - 8, x + 10, y + 8, text)


def board(home, away, clock="8:02", shot="14", fouls="2"):
    return numbers([t(100, f"PHI {home}"), t(200, f"IND {away}"), t(300, clock), t(400, shot), t(500, fouls),
                    t(600, "45%")])


def test_numbers_skip_clock_and_percent():
    assert sorted(v for *_, v in board(52, 48)) == [2, 14, 48, 52]


def test_score_spots_are_rising_numbers_over_fifty():
    samples = [board(10 + 5 * k, 8 + 5 * k, shot=str(24 - k % 20), fouls=str(k % 5)) for k in range(20)]
    assert sorted(x for x, _, _ in score_spots(samples)) == [100, 200]


SPOTS = [(100, 500, 0), (200, 500, 0)]


def gained(early, late):
    vals = clean(early + late, SPOTS)
    return scored(vals[:len(early)], vals[len(early):])


def test_scored_needs_small_gain_on_score_spot():
    assert gained([board(52, 48)], [board(52, 50)])
    assert gained([[], board(52, 48)], [board(52, 49), []])   # табло видно не на всех кадрах
    assert not gained([board(52, 48)], [board(52, 48, fouls="3")])
    assert not gained([board(52, 48)], [board(52, 55)])  # +7 — не штрафные
    assert not gained([board(52, 48)], [[]])              # табло нет — реклама


def test_clean_drops_misread_but_follows_real_jump():
    vals = clean([board(94, 90), board(46, 90), board(95, 90), board(95, 110), board(95, 110)], SPOTS)
    assert [v[0] for v in vals] == [94, None, 95, 95, 95]
    assert [v[1] for v in vals] == [90, 90, 90, None, 110]   # 110 прочитано дважды — ряд сбился раньше
    assert gained([board(94, 90)], [board(6, 90), board(95, 90)])   # «6» вместо 96 не мешает увидеть +1


def test_stop_frames_skip_short_stops():
    assert stop_frames(Stop(100, 7, 1, 300)) is None
    assert stop_frames(Stop(100, 60, 1, 300)) == ([102, 105], [158, 163, 166])


def test_saved_stops_are_reused_without_reading(tmp_path):
    rs = [Run(0, 100, 720, 620), Run(160, 260, 620, 520), Run(300, 400, 520, 420)]
    cache = tmp_path / "game.ft-stops.txt"
    cache.write_text("100.0\n")
    assert [s.start for s in free_throw_stops("missing.mkv", rs, 6.0, cache)] == [100.0]


def test_kept_stop_is_not_cut():
    rs = [Run(0, 100, 720, 620), Run(160, 260, 620, 520)]
    assert len(segments(rs, 300)) == 2
    assert segments(rs + [Run(100, 160, 0, 0)], 300) == [(0.0, 262.0)]
