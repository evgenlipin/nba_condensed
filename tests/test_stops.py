import cv2

from nbacondensed.joints import TILE_H, TILE_W
from nbacondensed.stops import Stop, clock_text, stop_times, stops, stops_sheets
from nbacondensed.timeline import Run
from tests.conftest import FIXTURES


def test_stops_only_long_gaps():
    rs = [Run(0, 50, 720, 670, 1), Run(53, 100, 670, 623, 1), Run(160, 200, 623, 583, 1), Run(900, 950, 720, 670, 2)]
    assert stops(rs, 6) == [Stop(100, 60, 1, 623), Stop(200, 700, 1, 583)]


def test_stop_times_short_and_long():
    assert stop_times(Stop(100, 60, 1, 0)) == (103, 130, 155)
    assert stop_times(Stop(100, 6, 1, 0)) == (103, 103, 103)


def test_clock_text():
    assert clock_text(623) == "10:23"
    assert clock_text(42.5) == "0:42.5"


def test_sheets_on_fixture(tmp_path):
    rs = [Run(0.0, 1.0, 720, 719, 1), Run(7.5, 8.0, 719, 718.5, 1)]
    paths = stops_sheets(str(FIXTURES / "espn_8s.mkv"), rs, 5, 6, tmp_path, "g")
    assert paths == [tmp_path / "g.stops-01.jpg"]
    assert cv2.imread(str(paths[0])).shape == (TILE_H, TILE_W * 3, 3)
    assert (tmp_path / "g.stops.csv").read_text() == "n,start,length,period,clock\n1,1.0,6.5,1,719\n"
