from dataclasses import dataclass

from nbacondensed.timeline import Run

REGULATION = 2880.0
OVERTIME = 300.0
CONTINUITY_TOL = 1.5
DEVIATION_OK = 0.01


@dataclass
class Report:
    periods: int
    running: float
    expected: float
    breaks: int
    kept: float
    segments: int

    @property
    def deviation(self) -> float:
        return (self.running - self.expected) / self.expected

    @property
    def ok(self) -> bool:
        return abs(self.deviation) <= DEVIATION_OK and not self.breaks

    def text(self, duration: float, details: bool = False, readings: str = "cache/<game>.readings.csv") -> str:
        """Строка отчёта; ⚠ — выход за норму: часы шли не 48:00 (±1 %) или часы скачут на стыках кусков."""
        status = ("✓" if self.ok else f"⚠ the game clock doesn't add up, so part of the game may be missing: "
                                      f"open an issue with this line and {readings}")
        line = f"  condensed: {fmt(self.kept)} {status}"
        if details:
            shorter = f"{duration / self.kept:.1f}× shorter" if self.kept else "nothing kept"
            line = f"  {fmt(duration)} → {fmt(self.kept)} ({shorter}) {status}"
        if not details:
            return line
        periods = f"quarters {min(self.periods, 4)}"
        if self.periods > 4:
            periods += f" + overtimes {self.periods - 4}"
        dev = f"{self.deviation:+.1%}" + ("" if abs(self.deviation) <= DEVIATION_OK else " ⚠ over 1% tolerance")
        jumps = f"clock jumps at joins {self.breaks}" + (" ⚠ see cache/<game>.timeline.csv" if self.breaks else "")
        return (f"{line}\n  {periods}, game clock ran {fmt(self.running)} (expected {fmt(self.expected)}, {dev}), "
                f"{jumps}; segments {self.segments}")


def fmt(s: float) -> str:
    s = int(round(s))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def breaks(rs: list[Run]) -> int:
    """Внутри четверти часы на старте отрезка должны показывать то же, что на конце предыдущего."""
    return sum(1 for a, b in zip(rs, rs[1:])
               if a.period == b.period and abs(a.v_end - b.v_start) > CONTINUITY_TOL)


def report(rs: list[Run], segs: list[tuple[float, float]]) -> Report:
    periods = max((r.period for r in rs), default=0)
    expected = REGULATION + OVERTIME * max(0, periods - 4)
    return Report(periods=periods, running=sum(r.length for r in rs), expected=expected, breaks=breaks(rs),
                  kept=sum(e - s for s, e in segs), segments=len(segs))
