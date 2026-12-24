import re
from dataclasses import dataclass

import cv2
import numpy as np
from rapidocr_onnxruntime import RapidOCR

STRIP_TOP = 0.78  # табло трансляции — в нижней части кадра; выше — часы арены
UPSCALE = 2

# справа вплотную бывают часы атаки («9:44 16» → «9:4416», «8:05 :14» → «8:05:14») — после секунд не мешают
_MSS = re.compile(r"(?<![\d:.])(\d{1,2}):(\d{2})(?![.A-Za-z])")
_SSS = re.compile(r"(?<![\d.])(\d{1,2})\.(\d)(?![.A-Za-z])")


def parse_clock(text: str) -> float | None:
    """Секунды до конца четверти из «8:02», «10:37», «32.0», «:13.8»; иначе None.

    Не нашлось в склеенном тексте — по словам: «2OT» читается как «201», и «20111.4» часов уже не содержит.
    Слово перед словом на букву («7:00 PM») — не часы."""
    v = _parse_clock(text)
    if v is not None:
        return v
    words = text.split()
    for word, nxt in zip(words, words[1:] + [""]):
        if not nxt[:1].isalpha() and (v := _parse_clock(word)) is not None:
            return v
    return None


def _parse_clock(text: str) -> float | None:
    t = text.replace(" ", "").replace("O", "0").replace("o", "0")
    m = _MSS.search(t)
    if m:
        mins, secs = int(m.group(1)), int(m.group(2))
        if mins <= 12 and secs < 60:
            return mins * 60 + secs
        return None
    m = _SSS.search(t)
    if m:
        secs = int(m.group(1))
        if secs < 60:
            return secs + int(m.group(2)) / 10
    return None


def is_mss(text: str) -> bool:
    return _MSS.search(text.replace(" ", "")) is not None


@dataclass
class Text:
    x0: int
    y0: int
    x1: int
    y1: int
    text: str

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2


class Ocr:
    def __init__(self, threads: int = 1):
        self._engine = RapidOCR(det_limit_type="max", det_limit_side_len=2000,
                                intra_op_num_threads=threads, inter_op_num_threads=threads)

    def texts(self, frame: np.ndarray) -> list[Text]:
        """Все надписи нижней полосы кадра, координаты — в кадре."""
        top = int(frame.shape[0] * STRIP_TOP)
        strip = cv2.resize(frame[top:], None, fx=UPSCALE, fy=UPSCALE, interpolation=cv2.INTER_CUBIC)
        result, _ = self._engine(strip)
        out = []
        for box, text, _score in result or []:
            xs = [p[0] / UPSCALE for p in box]
            ys = [p[1] / UPSCALE + top for p in box]
            out.append(Text(int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys)), text))
        return out

    def read(self, crop: np.ndarray) -> str:
        """Текст вырезки целиком, без поиска надписей — быстро."""
        crop = cv2.resize(crop, None, fx=UPSCALE, fy=UPSCALE, interpolation=cv2.INTER_CUBIC)
        result, _ = self._engine(crop, use_det=False, use_cls=False)
        if not result:
            return ""
        return "".join(r[0] for r in result)
