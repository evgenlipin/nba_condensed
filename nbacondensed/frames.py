import os
import subprocess
from collections.abc import Iterator

import numpy as np

WIDTH = 960
HEIGHT = 540
VAAPI_DEVICE = "/dev/dri/renderD128"


def ffmpeg_cmd(path: str, fps: float, start: float = 0.0, duration: float | None = None,
               hw: bool = True) -> list[str]:
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-v", "fatal"]
    if hw:
        cmd += ["-hwaccel", "vaapi", "-hwaccel_device", VAAPI_DEVICE, "-hwaccel_output_format", "vaapi"]
    if start:
        cmd += ["-ss", f"{start:.3f}"]
    if duration is not None:
        cmd += ["-t", f"{duration:.3f}"]
    cmd += ["-i", path, "-an", "-sn", "-dn"]
    if hw:
        vf = f"fps={fps},scale_vaapi=w={WIDTH}:h={HEIGHT},hwdownload,format=nv12,format=bgr24"
    else:
        vf = f"fps={fps},scale={WIDTH}:{HEIGHT},format=bgr24"
    return cmd + ["-vf", vf, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]


_vaapi_failed = False


def uses_vaapi() -> bool:
    return os.path.exists(VAAPI_DEVICE) and not _vaapi_failed


def read_frames(path: str, fps: float = 2.0, start: float = 0.0, duration: float | None = None,
                hw: bool | None = None) -> Iterator[tuple[float, np.ndarray]]:
    """Кадры (время в файле, BGR HxWx3) с шагом 1/fps."""
    global _vaapi_failed
    auto = hw is None
    if auto:
        hw = uses_vaapi()
    got = False
    for item in _decode(path, fps, start, duration, hw):
        got = True
        yield item
    if auto and hw and not got and os.path.exists(path):
        for item in _decode(path, fps, start, duration, False):
            if not _vaapi_failed:
                _vaapi_failed = True
                print("  GPU decoding didn't work, using the CPU (slower)", flush=True)
            yield item


def _decode(path: str, fps: float, start: float, duration: float | None,
            hw: bool) -> Iterator[tuple[float, np.ndarray]]:
    size = WIDTH * HEIGHT * 3
    proc = subprocess.Popen(ffmpeg_cmd(path, fps, start, duration, hw), stdout=subprocess.PIPE)
    try:
        i = 0
        while True:
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            yield start + i / fps, np.frombuffer(buf, np.uint8).reshape(HEIGHT, WIDTH, 3)
            i += 1
        # упавший посреди файла ffmpeg иначе выглядел бы как конец файла
        if proc.wait() != 0 and i > 0:
            raise RuntimeError(f"ffmpeg stopped at {start + i / fps:.0f} s: {path}")
    finally:
        proc.stdout.close()
        proc.kill()
        proc.wait()
