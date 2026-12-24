import os

import pytest

import nbacondensed.frames as fr
from nbacondensed.analyze import duration
from nbacondensed.frames import HEIGHT, VAAPI_DEVICE, WIDTH, read_frames
from tests.conftest import FIXTURES

CLIP = str(FIXTURES / "espn_8s.mkv")


@pytest.mark.parametrize("hw", [
    pytest.param(True, marks=pytest.mark.skipif(not os.path.exists(VAAPI_DEVICE), reason="no VAAPI device")),
    False,
])
def test_frames_step_and_shape(hw):
    frames = list(read_frames(CLIP, fps=2, hw=hw))
    assert abs(len(frames) - duration(CLIP) * 2) <= 2
    times = [t for t, _ in frames]
    assert times[:3] == [0.0, 0.5, 1.0]
    assert frames[0][1].shape == (HEIGHT, WIDTH, 3)


def test_frames_with_start_offset():
    times = [t for t, _ in read_frames(CLIP, fps=2, start=2.0, duration=2.0)]
    assert times[0] == 2.0 and 3 <= len(times) <= 5


def test_missing_file_yields_nothing():
    assert list(read_frames(str(FIXTURES / "missing.mkv"), fps=2)) == []


def test_broken_vaapi_falls_back_to_cpu(monkeypatch, capsys):
    monkeypatch.setattr(fr, "VAAPI_DEVICE", "/dev/null")
    monkeypatch.setattr(fr, "_vaapi_failed", False, raising=False)
    first = list(read_frames(CLIP, fps=2, duration=2.0))
    second = list(read_frames(CLIP, fps=2, start=2.0, duration=2.0))
    assert first and first[0][1].shape == (HEIGHT, WIDTH, 3) and second
    assert capsys.readouterr().out.count("GPU decoding didn't work, using the CPU (slower)") == 1


def test_missing_file_no_cpu_retry_message(monkeypatch, capsys):
    monkeypatch.setattr(fr, "VAAPI_DEVICE", "/dev/null")
    monkeypatch.setattr(fr, "_vaapi_failed", False, raising=False)
    assert list(read_frames(str(FIXTURES / "missing.mkv"), fps=2)) == []
    assert "VAAPI" not in capsys.readouterr().out
