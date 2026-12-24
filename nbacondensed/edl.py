def edl(media: str, segs: list[tuple[float, float]]) -> str:
    """mpv EDL: путь как `%длина_в_байтах%путь`, чтобы пробелы, `,` и `;` в имени не ломали файл."""
    quoted = f"%{len(media.encode())}%{media}"
    lines = ["# mpv EDL v0"]
    lines += [f"{quoted},{s:.3f},{e - s:.3f}" for s, e in segs]
    return "\n".join(lines) + "\n"
