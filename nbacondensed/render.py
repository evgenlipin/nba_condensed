import os
import shutil
import subprocess
from pathlib import Path

DISK_RESERVE = 1 << 30


def concat_list(media: str, segs: list[tuple[float, float]]) -> str:
    """Список для concat-демультиплексора ffmpeg: один файл, отрезки через inpoint/outpoint."""
    escaped = os.path.abspath(media).replace("'", r"'\''")
    lines = ["ffconcat version 1.0"]
    for s, e in segs:
        lines += [f"file '{escaped}'", f"inpoint {s:.3f}", f"outpoint {e:.3f}"]
    return "\n".join(lines) + "\n"


def render_copy(media: str, duration: float, segs: list[tuple[float, float]], out: Path) -> None:
    """Новый файл без перекодирования; на стыке кусок может затянуться на долю секунды."""
    kept = sum(e - s for s, e in segs)
    need = int(os.path.getsize(media) * kept / duration) + DISK_RESERVE
    free = shutil.disk_usage(out.parent).free + (out.stat().st_size if out.exists() else 0)  # старый заменится
    if free < need:
        raise RuntimeError(f"not enough disk space: need ~{need >> 30} GB, free {free >> 30} GB — "
                           f"delete condensed files you've already watched (output/*.condensed.mkv)")
    lst = out.with_suffix(".ffconcat")
    lst.write_text(concat_list(media, segs))
    try:
        result = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-v", "error", "-safe", "0", "-f", "concat",
                                 "-i", str(lst), "-map", "0:v:0", "-map", "0:a:0", "-c", "copy", "-y", str(out)],
                                capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(f"ffmpeg failed ({result.returncode}): {result.stderr.strip()}")
    except BaseException:
        out.unlink(missing_ok=True)  # недописанный файл на гигабайты похож на готовый
        raise
    finally:
        lst.unlink(missing_ok=True)
