import pytest

from nbacondensed.locate import clock_box
from nbacondensed.ocr import Text, parse_clock
from tests.conftest import sheet_tile


@pytest.mark.parametrize("text,value", [
    ("8:02", 482), ("10:37", 637), ("32.0", 32.0), (":13.8", 13.8), (":39.5", 39.5), ("0.0", 0.0),
    ("12:00", 720), ("1ST8:02", 482), ("9:4416", 584), ("10:5114", 651), (":13.824", 13.8), ("8:05:14", 485), (":33.4:24", 33.4),
    # «2OT» второго овертайма распознаётся как «201» (DET@WAS, Scripps, 12.11)
    ("201 15.7", 15.7), ("201 11.4 ", 11.4), ("2O1 5.4", 5.4), ("2OT15.2", 15.2), ("201 4:32", 272),
])
def test_parse_clock(text, value):
    assert parse_clock(text) == value


@pytest.mark.parametrize("text", ["", "24", ":24", "21", "7:00PM", "30210/16", "52-30", "13:00", "8:02PM", "7:00 PM",
                                  "201"])
def test_parse_clock_rejects(text):
    assert parse_clock(text) is None


# значения часов на кадрах листов — прочитаны агентом-критиком по листам кадров
LABELED = [
    ("CLE_PHI_ESPN", 0, 482), ("CLE_PHI_ESPN", 2, 637), ("CLE_PHI_ESPN", 11, 32.0),
    ("DET_PHI_NBCS", 0, 600), ("HOU_SAS_Prime", 0, 475), ("LAL_UTA_Spectrum", 1, 485),
    ("MIL_PHI_BTVN", 0, 584), ("MIN_CLE_DAZN", 2, 39.5), ("NOP_DEN_GCSE", 0, 682), ("POR_LAL_NBC", 0, 662),
]


@pytest.mark.parametrize("name,k,value", LABELED)
def test_clock_read_on_every_channel(ocr, name, k, value):
    texts = ocr.texts(sheet_tile(name, k))
    assert value in [parse_clock(t.text) for t in texts]


def test_clock_box_prefers_frequent_mss():
    clock = [Text(600, 480, 680, 500, "8:02")]
    trap = [Text(860, 20, 900, 30, "10:35")]
    shot = [Text(695, 480, 717, 500, "21")]
    box = clock_box([clock + shot] * 6 + [trap] * 2)
    assert box == (596, 477, 684, 503)


def test_clock_box_none_without_enough_hits():
    assert clock_box([[Text(0, 0, 10, 10, "8:02")]] * 2) is None


def test_clock_box_not_negative_at_left_edge():
    assert clock_box([[Text(1, 480, 60, 500, "8:02")]] * 6)[0] == 0
