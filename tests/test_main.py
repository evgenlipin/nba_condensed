from argparse import Namespace

from nbacondensed.__main__ import claimed, new_recordings

FILE = Namespace(mpv=False, keep_free_throws=False)
MPV = Namespace(mpv=True, keep_free_throws=False)
FT = Namespace(mpv=False, keep_free_throws=True)


def setup(tmp_path):
    games, cache = tmp_path / "games", tmp_path / "cache"
    games.mkdir()
    cache.mkdir()
    for name in ("A @ B.mkv", "C @ D.MP4", "E @ F.mkv", "notes.txt", ".gitkeep"):
        (games / name).touch()
    return games, cache


def test_new_recordings_are_ones_without_a_finished_file(tmp_path):
    games, cache = setup(tmp_path)
    (cache / "A @ B.done").touch()             # файл сделан (потом мог быть удалён после просмотра)
    (cache / "E @ F.readings.csv").touch()     # часы прочитаны, файл не доделан (Ctrl-C, нет места)
    assert new_recordings(games, cache, FILE) == [str(games / "C @ D.MP4"), str(games / "E @ F.mkv")]


def test_mpv_run_does_not_count_as_file_made(tmp_path):
    games, cache = setup(tmp_path)
    (cache / "C @ D.mpv.done").touch()
    (cache / "A @ B.done").touch()
    assert new_recordings(games, cache, MPV) == [str(games / "E @ F.mkv")]
    assert str(games / "C @ D.MP4") in new_recordings(games, cache, FILE)


def test_free_throw_version_tracked_separately(tmp_path):
    games, cache = setup(tmp_path)
    (cache / "A @ B.done").touch()
    assert str(games / "A @ B.mkv") in new_recordings(games, cache, FT)


def test_second_run_of_same_game_is_refused(tmp_path):
    lock = tmp_path / "game.lock"
    with claimed(lock) as first:
        with claimed(lock) as second:
            assert first and not second
    with claimed(lock) as again:
        assert again
