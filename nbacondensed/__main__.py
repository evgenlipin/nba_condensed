import argparse
import csv
import fcntl
import os
import sys
from contextlib import contextmanager
from pathlib import Path

from nbacondensed import segments as seg
from nbacondensed.analyze import FPS, analyze, duration
from nbacondensed.edl import edl
from nbacondensed.free_throws import free_throw_stops
from nbacondensed.joints import joints_sheet
from nbacondensed.render import render_copy
from nbacondensed.report import fmt, report
from nbacondensed.stops import stops_sheets
from nbacondensed.timeline import Run, timeline

OUTPUT = Path("output")
MPV = OUTPUT / "mpv"
CACHE = Path("cache")
GAMES = Path("games")
VIDEO = {".mkv", ".mp4", ".ts", ".m4v"}


def process(media: str, args: argparse.Namespace) -> None:
    stem = Path(media).stem
    dur = duration(media)
    readings = CACHE / f"{stem}.readings.csv"
    rs = timeline(analyze(media, readings, args.fps))
    kept = free_throw_stops(media, rs, args.min_gap, CACHE / f"{stem}.ft-stops.txt") if args.keep_free_throws else []
    segs = seg.segments(rs + [Run(s.start, s.start + s.length, 0, 0) for s in kept], dur,
                        args.pad_before, args.pad_after, args.min_gap)

    with (CACHE / f"{stem}.timeline.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["start", "end", "v_start", "v_end", "period"])
        w.writerows([f"{r.start:.1f}", f"{r.end:.1f}", r.v_start, r.v_end, r.period] for r in rs)
    name = f"{stem}.ft" if args.keep_free_throws else stem
    edl_path = MPV / f"{name}.edl"
    edl_path.write_text(edl(os.path.relpath(media, MPV), segs))
    print(report(rs, segs).text(dur, args.details, str(readings)), flush=True)
    if args.keep_free_throws and args.details:
        print(f"  free throws kept: {len(kept)} (+{fmt(sum(s.length for s in kept))})", flush=True)

    if args.joints:
        joints_sheet(media, segs, args.joints, args.pad_before, CACHE / f"{name}.joints.jpg")
    if args.stops:
        stops_sheets(media, rs, args.stops, args.min_gap, CACHE, stem)
    if args.mpv:
        print(f'  watch: mpv "{edl_path}"', flush=True)
    else:
        print("  making the file (about a minute)…", flush=True)
        out = OUTPUT / f"{name}.condensed.mkv"
        render_copy(media, dur, segs, out)
        print(f'  watch: "{out}" (opens in any player)', flush=True)
        print(f'  or in mpv, without the file: mpv "{edl_path}"', flush=True)
    done_markers(CACHE, stem, args)[0].touch()


def done_markers(cache: Path, stem: str, args: argparse.Namespace) -> list[Path]:
    """Отметки «матч готов» для этого режима; первая — та, что пишет запуск. Удалённый после просмотра файл не
    переделывается, а недоделанный (Ctrl-C, нет места) — переделывается."""
    name = f"{stem}.ft" if args.keep_free_throws else stem
    full = cache / f"{name}.done"
    return [cache / f"{name}.mpv.done", full] if args.mpv else [full]


def new_recordings(games: Path, cache: Path, args: argparse.Namespace) -> list[str]:
    return [str(p) for p in sorted(games.iterdir())
            if p.suffix.lower() in VIDEO and not any(m.exists() for m in done_markers(cache, p.stem, args))]


@contextmanager
def claimed(lock: Path):
    """Матч за этим запуском, если его не обрабатывает другой; блокировка снимается и при падении процесса."""
    with lock.open("w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield True


def main() -> None:
    p = argparse.ArgumentParser(prog="nbacondensed",
                                description="Condensed NBA game: cut the breaks by the game clock on screen")
    p.add_argument("files", nargs="*",
                   help='game recordings; quote names with spaces: "games/<game>.mkv"; none — all new ones in games/')
    p.add_argument("--mpv", action="store_true",
                   help="only a playlist for mpv (output/mpv/<game>.edl): instant, no new file; "
                        "by default the program also writes output/<game>.condensed.mkv (~half the recording)")
    p.add_argument("--render", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--keep-free-throws", action="store_true",
                   help="experimental: keep free-throw stoppages whole, from the foul to the last shot "
                        "(finds about 3 in 4; first run adds a few minutes); files get .ft in the name")
    p.add_argument("--details", action="store_true", help="spoilers: periods, overtimes, game clock")
    p.add_argument("--pad-before", type=float, default=seg.PAD_BEFORE,
                   help="seconds kept before the clock starts (default %(default)s)")
    p.add_argument("--pad-after", type=float, default=seg.PAD_AFTER,
                   help="seconds kept after the clock stops (default %(default)s)")
    p.add_argument("--min-gap", type=float, default=seg.MIN_GAP,
                   help="stoppages shorter than this many seconds are not cut (default %(default)s)")
    p.add_argument("--fps", type=float, default=FPS,
                   help="frames per second for reading the clock; applies only to a fresh read (default %(default)s)")
    p.add_argument("--joints", type=int, default=0, metavar="N",
                   help="contact sheet of frames at N joins, for checking: cache/<game>.joints.jpg")
    p.add_argument("--stops", type=int, default=0, metavar="N",
                   help="frame sheets for N cut stops (research): cache/<game>.stops-*.jpg")
    args = p.parse_args()

    MPV.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(exist_ok=True)
    files = args.files or new_recordings(GAMES, CACHE, args)
    if not files:
        print("no new recordings in games/ — put a game there, or name a processed one to redo it", flush=True)
    failed = 0
    for media in files:
        if not os.path.exists(media):
            print(f'{media}: no such file (put recordings in games/; quote names with spaces: "games/<game>.mkv")',
                  flush=True)
            failed += 1
            continue
        print(f"{Path(media).stem}:", flush=True)
        try:
            with claimed(CACHE / f"{Path(media).stem}.lock") as mine:
                if mine and not args.files and any(m.exists() for m in done_markers(CACHE, Path(media).stem, args)):
                    print("  already done in another window — skipped", flush=True)
                elif mine:
                    process(media, args)
                else:
                    print("  already being processed in another window — skipped", flush=True)
        except RuntimeError as e:
            print(f"  error: {e}", flush=True)
            failed += 1
        except Exception as e:  # ошибка одного матча не останавливает остальные; Ctrl-C — останавливает
            print(f"  error: {type(e).__name__}: {e}", flush=True)
            failed += 1
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
