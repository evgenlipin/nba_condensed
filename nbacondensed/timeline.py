from dataclasses import dataclass

MAX_TICK_DROP = 1.5   # за один тик часы убывают на 1 с (или 0.5 с на последней минуте)
MAX_TICK_GAP = 2.1    # тики идущих часов — раз в секунду; больше — часы встали
OUTLIER = 3.0
QUARTER = 720.0
OVERTIME = 300.0
PERIOD_TOL = 30.0     # первое увиденное показание четверти — не позже 30 с после старта
PERIOD_END = 2.0
# PERIOD_TAIL выше нуля: конец четверти мог пройти без табло (повтор на 0:08 — и сразу перерыв)
CONTINUE_WINDOW = 900.0  # тайм-аут с рекламой — до ~15 мин записи
PERIOD_TAIL = 30.0    # конец четверти за кадром достраиваем, только если не хватает до 30 с
FULL_GAP_SHARE = 0.8
DISPLAY_STEP = 1.0    # табло показывает целые секунды: расхождение на 1 — округление, а не время за кадром


@dataclass
class Reading:
    t: float
    value: float | None


@dataclass
class Run:
    """Отрезок времени файла, когда часы шли."""
    start: float
    end: float
    v_start: float
    v_end: float
    period: int = 0

    @property
    def length(self) -> float:
        return self.end - self.start


def drop_outliers(readings: list[Reading]) -> list[Reading]:
    """Одиночное чтение, не согласное с обоими соседями, которые согласны между собой, — ошибка."""
    valid = [r for r in readings if r.value is not None]
    bad = set()
    for i in range(1, len(valid) - 1):
        p, c, n = valid[i - 1], valid[i], valid[i + 1]
        if (abs(c.value - p.value) > OUTLIER and abs(c.value - n.value) > OUTLIER
                and abs(p.value - n.value) <= OUTLIER + (n.t - p.t)):
            bad.add(id(c))
    return [Reading(r.t, None) if id(r) in bad else r for r in readings]


def runs(readings: list[Reading]) -> list[Run]:
    """Интервалы, где часы шли: цепочки тиков (смен показания) с шагом не больше MAX_TICK_GAP."""
    valid = [r for r in drop_outliers(readings) if r.value is not None]
    out: list[Run] = []
    cur: Run | None = None
    last_tick = None
    for prev, r in zip(valid, valid[1:]):
        drop = prev.value - r.value
        if drop == 0:
            continue
        is_tick = 0 < drop <= MAX_TICK_DROP and r.t - prev.t <= MAX_TICK_GAP
        if is_tick and cur is not None and r.t - last_tick <= MAX_TICK_GAP:
            cur.end, cur.v_end = r.t + 0.5, r.value
        else:
            if cur is not None:
                out.append(cur)
                cur = None
            if is_tick:
                # часы пошли где-то за секунду до первой смены показания — в среднем за полсекунды
                cur = Run(start=r.t - 0.5, end=r.t + 0.5, v_start=prev.value, v_end=r.value)
        last_tick = r.t if is_tick else last_tick
    if cur is not None:
        out.append(cur)
    return out


def bridge(rs: list[Run]) -> list[Run]:
    """Табло пропало, а часы после возврата убыли — время шло и за кадром: достраиваем отрезок."""
    out: list[Run] = []
    for r in rs:
        if out:
            a = out[-1]
            gap = r.start - a.end
            consumed = a.v_end - r.v_start
            if gap > 0 and DISPLAY_STEP < consumed <= gap + 2:
                if consumed >= FULL_GAP_SHARE * gap:
                    a.end, a.v_end = r.end, r.v_end
                    continue
                out.append(Run(r.start - consumed, r.start, a.v_end, r.v_start))
        out.append(r)
    return out


def starts_period(r: Run) -> bool:
    return r.v_start >= QUARTER - PERIOD_TOL or OVERTIME - PERIOD_TOL <= r.v_start <= OVERTIME


def new_period(a: Run, b: Run, a_continues: bool = False) -> bool:
    """Часы a дошли (или за кадром успели дойти) до нуля, b относится к началу следующей четверти или овертайма.

    a_continues — позже в записи четверть a продолжается: значит, она не кончилась за кадром."""
    full = QUARTER if b.v_start > OVERTIME else OVERTIME
    late_start = (not a_continues and PERIOD_TAIL < b.v_start <= QUARTER
                  and a.v_end + full - b.v_start <= b.start - a.end + DISPLAY_STEP)
    starts = starts_period(b) or late_start
    if a.v_end <= PERIOD_END:
        return starts
    return starts and not a_continues and a.v_end <= PERIOD_TAIL and a.v_end <= b.start - a.end


def continues(a: Run, b: Run) -> bool:
    """b — продолжение той же четверти: часы не прыгнули вверх и убыли не быстрее времени."""
    return b.start >= a.end - 1 and -DISPLAY_STEP <= a.v_end - b.v_start <= b.start - a.end + 2


def in_next_period(a: Run, c: Run, rs: list[Run]) -> bool:
    """c мелькнул на остановке следующей четверти: до и после c идут согласованные часы этой четверти."""
    between = [r for r in rs if r.start >= a.end - 1 and r.end <= c.start]
    for s in between:
        if not new_period(a, s):
            continue
        for p in between:
            if (p is s or continues(s, p)) and any(
                    d.start >= c.end and d.start - p.end <= CONTINUE_WINDOW and continues(p, d) for d in rs):
                return True
    return False


def follows(a: Run, b: Run, a_continues: bool = False) -> bool:
    """b может идти за a в одной игре: та же четверть или новая."""
    return b.start >= a.end - 1 and (continues(a, b) or new_period(a, b, a_continues))


def game_chain(rs: list[Run]) -> list[Run]:
    """Самая длинная по времени цепочка согласованных отрезков — это матч.

    Остальное — часы чужих матчей в той же области (обзоры в перерыве), ошибки чтения."""
    later = [any(continues(a, c) and c.start - a.end <= CONTINUE_WINDOW and not in_next_period(a, c, rs)
                 for c in rs[i + 1:]) for i, a in enumerate(rs)]
    best = [r.length for r in rs]
    prev: list[int | None] = [None] * len(rs)
    for j, b in enumerate(rs):
        for i in range(j):
            if follows(rs[i], b, later[i]) and best[i] + b.length > best[j]:
                best[j], prev[j] = best[i] + b.length, i
    if not rs:
        return []
    j: int | None = max(range(len(rs)), key=best.__getitem__)
    out = []
    while j is not None:
        out.append(rs[j])
        j = prev[j]
    return out[::-1]


def number_periods(rs: list[Run]) -> list[Run]:
    period = 1
    for prev, r in zip([None] + rs, rs):
        if prev is not None and new_period(prev, r):
            period += 1
        r.period = period
    return rs


def fill_period_edges(rs: list[Run]) -> list[Run]:
    """Начало и конец четверти за кадром: часы стартовали с 12:00 (5:00) и дошли до нуля, пока табло не было видно."""
    out: list[Run] = []
    for i, r in enumerate(rs):
        first = i == 0 or rs[i - 1].period != r.period
        if first:
            full = QUARTER if r.v_start > OVERTIME else OVERTIME
            missing = full - r.v_start
            room = r.start - (out[-1].end if out else 0.0)
            if DISPLAY_STEP < missing <= room:
                out.append(Run(r.start - missing, r.start, full, r.v_start, r.period))
        out.append(r)
        last = i == len(rs) - 1 or rs[i + 1].period != r.period
        if last and DISPLAY_STEP < r.v_end <= PERIOD_TAIL:
            room = (rs[i + 1].start if i + 1 < len(rs) else r.end + r.v_end) - r.end
            if r.v_end <= room:
                out.append(Run(r.end, r.end + r.v_end, r.v_end, 0.0, r.period))
    return out


def timeline(readings: list[Reading]) -> list[Run]:
    return fill_period_edges(number_periods(bridge(game_chain(runs(readings)))))
