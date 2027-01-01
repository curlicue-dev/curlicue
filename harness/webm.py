"""The first picture of a video, without a program for videos: a WebM with VP8 begins with a whole picture, and a WebP is that same picture with another label."""
SEGMENT, CLUSTER, GROUP, BLOCK, SIMPLE = 0x18538067, 0x1F43B675, 0xA0, 0xA1, 0xA3


def _number(data, at, marked=False):
    """A number of this format: the zeros at its front say how long it is. Answers (number, where it ends), and None for "until the end"."""
    first = data[at]
    long = 9 - first.bit_length()
    if long > 8:
        raise ValueError("no number")
    whole = int.from_bytes(data[at:at + long], "big")
    if marked:
        return whole, at + long
    value = whole & ((1 << 7 * long) - 1)
    return None if value == (1 << 7 * long) - 1 else value, at + long


def _frames(data, at, end):
    while at < end:
        name, at = _number(data, at, marked=True)
        size, at = _number(data, at)
        after = end if size is None else min(end, at + size)
        if name in (SEGMENT, CLUSTER, GROUP):
            yield from _frames(data, at, after)
        elif name in (BLOCK, SIMPLE):
            _, start = _number(data, at)                         # the track, then two bytes of time and one of signs
            yield data[start + 3:after]
        at = after


def poster(data):
    """A WebP, or b"" when there is none to be had."""
    try:
        for frame in _frames(data, 0, len(data)):
            if len(frame) > 10 and not frame[0] & 1 and frame[3:6] == b"\x9d\x01\x2a":
                body = b"WEBPVP8 " + len(frame).to_bytes(4, "little") + frame + b"\0" * (len(frame) % 2)
                return b"RIFF" + len(body).to_bytes(4, "little") + body
    except (IndexError, ValueError):
        pass
    return b""
