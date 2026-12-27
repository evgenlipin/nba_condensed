import pytest

from nbacondensed.timeline import Reading, bridge, drop_outliers, number_periods, runs, timeline


def clock(t0: float, t1: float, v0: float, step: float = 0.5, running: bool = True, tenths: bool = False):
    """Чтения с шагом step: часы идут (показ — целые секунды или десятые) или стоят на v0."""
    out = []
    t = t0
    while t < t1:
        v = v0 - (t - t0) if running else v0
        out.append(Reading(t, round(v, 1) if tenths else float(int(v + 0.999))))
        t += step
    return out


def test_running_clock_is_one_run_of_right_length():
    rs = runs(clock(100, 160, 600))
    assert len(rs) == 1
    assert abs(rs[0].length - 60) <= 1.5


def test_stopped_clock_gives_no_run():
    assert runs(clock(100, 160, 600, running=False)) == []


def test_stop_splits_runs():
    readings = clock(0, 30, 700) + clock(30, 60, 670, running=False) + clock(60, 90, 670)
    rs = runs(readings)
    assert len(rs) == 2
    assert abs(rs[0].end - 30) <= 1 and abs(rs[1].start - 60) <= 1


def test_last_minute_tenths():
    rs = runs(clock(0, 40, 45.0, tenths=True))
    assert len(rs) == 1 and abs(rs[0].length - 40) <= 1.5


def test_outlier_reading_dropped():
    readings = clock(0, 20, 600)
    readings[10] = Reading(readings[10].t, 182.0)
    assert len(runs(readings)) == 1
    assert drop_outliers(readings)[10].value is None


def test_missing_reading_does_not_split():
    readings = clock(0, 20, 600)
    readings[10] = Reading(readings[10].t, None)
    assert len(runs(readings)) == 1


def test_hidden_scoreboard_during_play_is_bridged():
    readings = clock(0, 20, 600) + [Reading(20 + i * 0.5, None) for i in range(20)] + clock(30, 50, 570)
    rs = timeline(readings)
    assert len(rs) == 1
    assert abs(rs[0].length - 50) <= 2


def test_hidden_scoreboard_during_stoppage_not_bridged():
    readings = (clock(0, 20, 600) + [Reading(20 + i * 0.5, None) for i in range(60)]
                + clock(50, 70, 580))
    rs = timeline(readings)
    assert len(rs) == 2
    assert abs(sum(r.length for r in rs) - 40) <= 2


def test_replay_then_live_play_adds_part_of_gap():
    # табло пропало на 40 с, часы за это время убыли на 10 — 10 с игры перед возвратом табло
    readings = clock(0, 20, 600) + [Reading(20 + i * 0.5, None) for i in range(80)] + clock(60, 80, 570)
    rs = timeline(readings)
    assert abs(sum(r.length for r in rs) - 50) <= 3
    assert any(abs(r.end - 60) <= 1.5 and abs(r.length - 10) <= 1.5 for r in rs)


def test_quarter_change_increments_period():
    readings = clock(0, 20, 15.0, tenths=True) + clock(20, 60, 0.0, running=False) + clock(60, 80, 720)
    rs = number_periods(bridge(runs(readings)))
    assert [r.period for r in rs] == [1, 2]


def test_upward_jump_inside_quarter_is_not_new_period():
    # часы чужого матча в обзоре — скачок вверх, но предыдущая четверть не дошла до нуля
    readings = clock(0, 30, 400) + clock(30, 40, 0, running=False) + clock(40, 50, 578) + clock(50, 60, 0, running=False) \
        + clock(60, 90, 370)
    rs = timeline(readings)
    assert {r.period for r in rs} == {1}
    assert abs(sum(r.length for r in rs) - 60) <= 2


def test_overtime_counted():
    readings = clock(0, 20, 20.0, tenths=True) + clock(20, 60, 0.0, running=False) + clock(60, 80, 300)
    rs = timeline(readings)
    assert max(r.period for r in rs) == 2


def test_missed_quarter_start_filled():
    # табло появилось, когда часы уже показывали 11:50, — 10 с игры перед этим
    readings = [Reading(i * 0.5, None) for i in range(200)] + clock(100, 130, 710)
    rs = timeline(readings)
    assert abs(rs[0].start - 89) <= 1.5 and rs[0].v_start == 720


def test_quarter_end_without_scoreboard_mid_game():
    # Q1 уходит в повтор на 0:10, табло возвращается уже во второй четверти — обе четверти в шкале
    readings = (clock(0, 30, 40.0, tenths=True) + [Reading(30 + i * 0.5, None) for i in range(200)]
                + clock(130, 230, 720))
    rs = timeline(readings)
    assert max(r.period for r in rs) == 2
    assert abs(sum(r.length for r in rs) - 140) <= 2


def test_foreign_clock_during_late_timeout_ignored():
    # Q2 на 0:20, тайм-аут; в перерыве 40 с идут часы чужого матча с 11:55; потом настоящие 0:20
    readings = (clock(0, 300, 320) + clock(300, 330, 20, running=False) + clock(330, 370, 715)
                + clock(370, 400, 20, running=False) + clock(400, 420, 20.0, tenths=True))
    rs = timeline(readings)
    assert all(r.v_start <= 320 for r in rs)
    assert {r.period for r in rs} == {1}


def test_foreign_overtime_like_clock_mid_quarter_ignored():
    # часы 4:45 чужого матча посреди своей четверти, своя стоит на 0:15
    readings = (clock(0, 300, 315) + clock(300, 330, 15, running=False) + clock(330, 345, 285)
                + clock(345, 360, 15, running=False) + clock(360, 375, 15.0, tenths=True))
    rs = timeline(readings)
    assert {r.period for r in rs} == {1}
    assert all(not (270 <= r.v_start <= 290) for r in rs)


def test_foreign_small_clock_in_next_quarter_keeps_previous_quarter():
    # Q1 уходит в повтор на 0:08; в Q2 на остановке 4 с мелькают чужие часы 0:05 — Q1 не должна выпасть
    readings = (clock(0, 60, 68.0, tenths=True) + [Reading(60 + i * 0.5, None) for i in range(280)]
                + clock(200, 400, 720) + clock(400, 430, 520, running=False) + clock(430, 434, 5.0, tenths=True)
                + clock(434, 460, 520, running=False) + clock(460, 600, 520))
    rs = timeline(readings)
    assert max(r.period for r in rs) == 2
    assert all(r.v_start > 6 for r in rs)


def test_foreign_small_clock_before_replay_keeps_previous_quarter():
    # после чужих 0:05 свои часы возвращаются на 8:35: пять секунд ушли на повтор
    readings = (clock(0, 60, 68.0, tenths=True) + [Reading(60 + i * 0.5, None) for i in range(280)]
                + clock(200, 400, 720) + clock(400, 430, 520, running=False) + clock(430, 434, 5.0, tenths=True)
                + clock(434, 460, 515, running=False) + clock(460, 600, 515))
    rs = timeline(readings)
    assert max(r.period for r in rs) == 2
    assert all(r.v_start > 6 for r in rs)


def test_foreign_small_clock_after_missed_quarter_start_keeps_previous_quarter():
    # начало Q2 тоже было за кадром: первое виденное показание — 10:00
    readings = (clock(0, 60, 68.0, tenths=True) + [Reading(60 + i * 0.5, None) for i in range(480)]
                + clock(300, 380, 600) + clock(380, 530, 520, running=False) + clock(530, 534, 5.0, tenths=True)
                + clock(534, 560, 520, running=False) + clock(560, 700, 520))
    rs = timeline(readings)
    assert max(r.period for r in rs) == 2
    assert any(r.period == 2 and r.v_start == 720 for r in rs)
    assert all(r.v_start > 6 for r in rs)


def test_foreign_small_clock_near_next_quarter_end_keeps_previous_quarter():
    # Q2 видна с 12:00 до 0:20: конец видимого отрезка не должен мешать распознать чужие 0:05
    readings = (clock(0, 60, 68.0, tenths=True) + [Reading(60 + i * 0.5, None) for i in range(280)]
                + clock(200, 900, 720) + clock(900, 930, 20, running=False) + clock(930, 934, 5.0, tenths=True)
                + clock(934, 960, 20, running=False) + clock(960, 1040, 20.0, tenths=True))
    rs = timeline(readings)
    assert max(r.period for r in rs) == 2
    assert all(r.v_start > 6 for r in rs)


def test_impossible_missed_quarter_start_is_foreign_clock():
    # между своими 0:08 и чужими 10:00 всего 20 с записи: две минуты начала Q2 там не помещаются
    readings = (clock(0, 120, 128.0, tenths=True) + [Reading(120 + i * 0.5, None) for i in range(40)]
                + clock(140, 180, 600))
    rs = timeline(readings)
    assert {r.period for r in rs} == {1}
    assert all(r.v_start <= 128 for r in rs)


@pytest.mark.parametrize("foreign", [290, 715])
def test_foreign_clock_in_timeout_then_own_clock_back_after_replay(foreign):
    # своя четверть стоит на 0:20, в тайм-аут 70 с чужих часов, свои возвращаются после повтора уже с 0:15
    readings = (clock(0, 300, 320) + clock(300, 330, 20, running=False) + clock(330, 400, foreign)
                + [Reading(400 + i * 0.5, None) for i in range(210)] + clock(505, 520, 15.0, tenths=True))
    rs = timeline(readings)
    assert {r.period for r in rs} == {1}
    assert all(r.v_start <= 320 for r in rs)


def test_overtime_after_quarter_end_without_scoreboard():
    # конец 4-й четверти за кадром (повтор на 0:08) — и сразу овертайм с 5:00
    readings = (clock(0, 20, 28.0, tenths=True) + [Reading(20 + i * 0.5, None) for i in range(260)]
                + clock(150, 200, 300))
    rs = timeline(readings)
    assert max(r.period for r in rs) == 2
    assert abs(sum(r.length for r in rs) - 78.5) <= 2


def test_missed_quarter_end_filled():
    readings = clock(0, 20, 30.0, tenths=True) + [Reading(20 + i * 0.5, None) for i in range(100)]
    rs = timeline(readings)
    assert abs(sum(r.length for r in rs) - 30) <= 1.5
