from nbacondensed.report import breaks, fmt, report
from nbacondensed.timeline import Run


def test_regulation_game():
    rs = [Run(0, 720, 720, 0, period=p) for p in range(1, 5)]
    r = report(rs, [(0, 3000)])
    assert r.periods == 4 and r.expected == 2880 and r.deviation == 0 and r.breaks == 0


def test_overtime_expected():
    rs = [Run(0, 10, 10, 0, period=p) for p in range(1, 6)]
    assert report(rs, []).expected == 2880 + 300


def test_continuity_break_counted():
    rs = [Run(0, 10, 700, 690, 1), Run(20, 30, 690, 680, 1), Run(40, 50, 600, 590, 1), Run(60, 70, 720, 710, 2)]
    assert breaks(rs) == 1


def test_text_normal_and_flags():
    ok = report([Run(0, 720, 720, 0, period=p) for p in range(1, 5)], [(0, 3000)]).text(7000)
    assert ok == "  condensed: 50:00 ✓"
    rs = [Run(0, 600, 720, 120, period=p) for p in range(1, 6)] + [Run(700, 710, 50, 40, period=5)]
    bad = report(rs, [(0, 3000)]).text(7000, details=True, readings="cache/g.readings.csv")
    assert "⚠ the game clock doesn't add up" in bad and "cache/g.readings.csv" in bad
    assert "quarters 4 + overtimes 1" in bad and "over 1% tolerance" in bad and "clock jumps at joins 1 ⚠" in bad


def test_no_spoilers_without_details():
    ot = [Run(0, 720, 720, 0, period=p) for p in range(1, 5)] + [Run(0, 300, 300, 0, period=5)]
    jumped = ot + [Run(400, 410, 50, 40, period=5)]
    for rs in (ot, jumped):
        r = report(rs, [(0, 3346)])
        plain = r.text(8019)
        assert all(w not in plain.lower() for w in ("quarter", "overtime", "period"))
        assert fmt(r.running) not in plain and fmt(r.expected) not in plain
        assert fmt(8019) not in plain and "shorter" not in plain
        detailed = r.text(8019, details=True)
        assert "overtimes 1" in detailed and fmt(r.expected) in detailed
    assert "✓" in report(ot, [(0, 3346)]).text(8019)
    assert "⚠" in report(jumped, [(0, 3346)]).text(8019)


def test_fmt():
    assert fmt(2880) == "48:00" and fmt(7385) == "2:03:05"
