from nbacondensed.edl import edl


def test_edl_lines():
    media = "../games/NBA_x_CLE @ PHI, alt.mkv"
    text = edl(media, [(10.0, 20.5), (30.0, 40.0)])
    n = len(media.encode())
    assert text.splitlines() == ["# mpv EDL v0", f"%{n}%{media},10.000,10.500", f"%{n}%{media},30.000,10.000"]


def test_edl_length_in_utf8_bytes():
    media = "матч.mkv"
    assert edl(media, [(0.0, 1.0)]).splitlines()[1].startswith(f"%{len(media.encode())}%")
