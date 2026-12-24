import json
import subprocess

import pytest

from nbacondensed.analyze import duration
from nbacondensed.render import concat_list, render_copy
from tests.conftest import FIXTURES

CLIP = str(FIXTURES / "espn_8s.mkv")


def stream_durations(path: str) -> dict[str, float]:
    """Длительность видео и звука по последнему пакету — расхождение = звук уехал."""
    out = {}
    for kind in ("v", "a"):
        res = subprocess.run(["ffprobe", "-v", "error", "-select_streams", f"{kind}:0", "-show_entries",
                              "packet=pts_time,duration_time", "-of", "json", path],
                             check=True, capture_output=True, text=True).stdout
        pkts = [p for p in json.loads(res)["packets"] if "pts_time" in p]
        last = max(pkts, key=lambda p: float(p["pts_time"]))
        out[kind] = float(last["pts_time"]) + float(last.get("duration_time", 0))
    return out


def test_failed_render_leaves_no_files(tmp_path, monkeypatch):
    out = tmp_path / "clip.condensed.mkv"

    def broken_ffmpeg(cmd, **kwargs):
        out.write_bytes(b"half")
        return subprocess.CompletedProcess(cmd, 1, stderr="broken video")

    monkeypatch.setattr(subprocess, "run", broken_ffmpeg)
    with pytest.raises(RuntimeError, match="broken video"):
        render_copy(CLIP, 10.0, [(1.0, 3.0)], out)
    assert list(tmp_path.iterdir()) == []


def test_successful_render_does_not_relay_ffmpeg_messages(tmp_path, monkeypatch, capsys):
    out = tmp_path / "clip.condensed.mkv"

    def noisy_ffmpeg(cmd, **kwargs):
        assert kwargs["capture_output"] and kwargs["text"]
        return subprocess.CompletedProcess(cmd, 0, stderr="reference count 1 overflow\n")

    monkeypatch.setattr(subprocess, "run", noisy_ffmpeg)
    render_copy(CLIP, 10.0, [(1.0, 3.0)], out)
    assert capsys.readouterr().err == ""


def test_render_copy_keeps_segments_and_sync(tmp_path):
    out = tmp_path / "clip.condensed.mkv"
    segs = [(1.0, 3.0), (6.0, 9.0)]
    render_copy(CLIP, duration(CLIP), segs, out)
    d = duration(str(out))
    assert 5.0 <= d <= duration(CLIP)  # начало отрезка уезжает к ключевому кадру раньше — запас только растёт
    s = stream_durations(str(out))
    assert abs(s["v"] - s["a"]) < 0.3
    assert not out.with_suffix(".ffconcat").exists()


def test_concat_list_escapes_quote():
    text = concat_list("/project/games/it's.mkv", [(1.0, 2.0)])
    assert text.splitlines() == ["ffconcat version 1.0", r"file '/project/games/it'\''s.mkv'",
                                 "inpoint 1.000", "outpoint 2.000"]
