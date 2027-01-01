"""A smaller copy of a picture, as a JPG, or one of an exact size, as a PNG. Made by GDI+, which every Windows has. For the way to a phone and back."""
import ctypes
import tempfile
import threading
import uuid
from ctypes import wintypes
from pathlib import Path

JPG, PNG, QUALITY = "557cf401-1a04-11d3-9a73-0000f81ef32e", "557cf406-1a04-11d3-9a73-0000f81ef32e", "1d5be4b5-fa4a-452d-9cdd-5db35105e7eb"


class _Start(ctypes.Structure):
    _fields_ = [("version", ctypes.c_uint32), ("told", ctypes.c_void_p), ("quiet", wintypes.BOOL), ("codecs", wintypes.BOOL)]


class _Wish(ctypes.Structure):
    _fields_ = [("count", ctypes.c_uint32), ("guid", ctypes.c_byte * 16), ("many", ctypes.c_uint32), ("kind", ctypes.c_uint32), ("value", ctypes.c_void_p)]


_lock, _plus = threading.Lock(), None


def _library():
    global _plus
    with _lock:
        if _plus is None:
            library, token = ctypes.WinDLL("gdiplus"), ctypes.c_size_t()
            if library.GdiplusStartup(ctypes.byref(token), ctypes.byref(_Start(1, None, False, False)), None):
                raise OSError("GDI+ did not start.")
            _plus = library
        return _plus


def _must(status):
    if status:
        raise ValueError(f"The picture cannot be read ({status}).")


def jpg(data, side, quality=82):
    """data: a PNG or JPG. Its longer side becomes at most `side` points. Raises ValueError when it is no picture."""
    def fit(wide, high):
        scale = min(1, side / max(wide, high, 1))
        size = max(1, round(wide * scale)), max(1, round(high * scale))
        return size, (0, 0, *size)
    return _drawn(data, fit, JPG, quality)


def png(data, width, height):
    """Exactly this size. What does not fit the shape is cut off at the sides, the same on both."""
    def fill(wide, high):
        scale = max(width / max(wide, 1), height / max(high, 1))
        w, h = max(width, round(wide * scale)), max(height, round(high * scale))
        return (width, height), ((width - w) // 2, (height - h) // 2, w, h)
    return _drawn(data, fill, PNG)


def _drawn(data, place, kind, quality=82):
    """place(wide, high) says how big the new one is, and where the old one goes in it."""
    plus, whole, small, pen = _library(), ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    with tempfile.TemporaryDirectory(prefix="curlicue-", ignore_cleanup_errors=True) as folder:
        source, target = Path(folder) / "a", Path(folder) / "b"
        source.write_bytes(data)
        try:
            _must(plus.GdipCreateBitmapFromFile(ctypes.c_wchar_p(str(source)), ctypes.byref(whole)))
            wide, high = ctypes.c_uint32(), ctypes.c_uint32()
            _must(plus.GdipGetImageWidth(whole, ctypes.byref(wide)))
            _must(plus.GdipGetImageHeight(whole, ctypes.byref(high)))
            (w, h), box = place(wide.value, high.value)
            _must(plus.GdipCreateBitmapFromScan0(w, h, 0, 0x21808, None, ctypes.byref(small)))      # 24 bits a point
            _must(plus.GdipGetImageGraphicsContext(small, ctypes.byref(pen)))
            _must(plus.GdipGraphicsClear(pen, ctypes.c_uint32(0xFFFFFFFF)))
            plus.GdipSetInterpolationMode(pen, 7)                # the best one, or a small copy flickers
            plus.GdipSetPixelOffsetMode(pen, 2)
            _must(plus.GdipDrawImageRectI(pen, whole, *box))
            value = ctypes.c_uint32(quality)
            wish = _Wish(1, (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(QUALITY).bytes_le), 1, 4, ctypes.cast(ctypes.byref(value), ctypes.c_void_p))
            _must(plus.GdipSaveImageToFile(small, ctypes.c_wchar_p(str(target)), (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(kind).bytes_le), ctypes.byref(wish) if kind == JPG else None))
        finally:
            if pen:
                plus.GdipDeleteGraphics(pen)
            for one in (small, whole):
                if one:
                    plus.GdipDisposeImage(one)
        return target.read_bytes()
