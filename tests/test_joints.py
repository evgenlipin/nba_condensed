import cv2

from nbacondensed.joints import TILE_H, TILE_W, joint_times, joints_sheet
from tests.conftest import FIXTURES


def test_joint_times_around_cut():
    segs = [(10.0, 50.0), (100.0, 160.0)]
    assert joint_times(segs, 5, pad_before=3) == [(49.5, 75.0, 100.3, 104.0)]


def test_joint_times_spread_and_limited():
    segs = [(i * 100.0, i * 100.0 + 50) for i in range(21)]
    times = joint_times(segs, 5, 3)
    assert len(times) == 5
    assert times[0][0] < 100 and times[-1][0] > 1500


def test_no_cuts_no_sheet(tmp_path):
    assert joints_sheet("x.mkv", [(0.0, 10.0)], 5, 3, tmp_path / "j.jpg") == 0


def test_sheet_on_fixture(tmp_path):
    out = tmp_path / "j.jpg"
    assert joints_sheet(str(FIXTURES / "espn_8s.mkv"), [(0.0, 2.0), (6.0, 9.0)], 3, 1, out) == 1
    assert cv2.imread(str(out)).shape == (TILE_H, TILE_W * 4, 3)
