"""Locks messages between this PC and a phone, so that the server between them cannot read or change them.

AES-256-GCM of Windows itself (CNG), because Python brings no such lock along. The same format as in the browser of the phone
(cloud/site/phone.js): 12 random bytes, the locked text, and 16 bytes that show whether something was changed on the way."""
import base64
import ctypes
import hashlib
import hmac
import os
from ctypes import wintypes

_cng = ctypes.WinDLL("bcrypt")
NONCE, TAG = 12, 16


class Broken(ValueError):
    """It was changed on the way, or locked with another key."""


class _Info(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.ULONG), ("dwInfoVersion", wintypes.ULONG), ("pbNonce", ctypes.c_char_p), ("cbNonce", wintypes.ULONG), ("pbAuthData", ctypes.c_char_p), ("cbAuthData", wintypes.ULONG),
                ("pbTag", ctypes.c_void_p), ("cbTag", wintypes.ULONG), ("pbMacContext", ctypes.c_void_p), ("cbMacContext", wintypes.ULONG), ("cbAAD", wintypes.ULONG), ("cbData", ctypes.c_ulonglong), ("dwFlags", wintypes.ULONG)]


_cng.BCryptOpenAlgorithmProvider.argtypes = [ctypes.POINTER(ctypes.c_void_p), wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.ULONG]
_cng.BCryptSetProperty.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_void_p, wintypes.ULONG, wintypes.ULONG]
_cng.BCryptGenerateSymmetricKey.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p, wintypes.ULONG, ctypes.c_char_p, wintypes.ULONG, wintypes.ULONG]
_cng.BCryptDestroyKey.argtypes = [ctypes.c_void_p]
for _work in (_cng.BCryptEncrypt, _cng.BCryptDecrypt):
    _work.argtypes = [ctypes.c_void_p, ctypes.c_char_p, wintypes.ULONG, ctypes.c_void_p, ctypes.c_void_p, wintypes.ULONG, ctypes.c_void_p, wintypes.ULONG, ctypes.POINTER(wintypes.ULONG), wintypes.ULONG]


def _must(status):
    if status:
        raise OSError(f"Windows could not lock this ({status & 0xFFFFFFFF:#x}).")


def part(key, name):
    """A key or a sign of its own for each use, made from the one key in the link."""
    return hmac.new(key, name.encode(), hashlib.sha256).digest()


def letters(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def from_letters(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class Lock:
    def __init__(self, key):
        if len(key) != 32:
            raise ValueError("The key has 32 bytes.")
        self.way, self.key = ctypes.c_void_p(), ctypes.c_void_p()
        _must(_cng.BCryptOpenAlgorithmProvider(ctypes.byref(self.way), "AES", None, 0))
        mode = ctypes.create_unicode_buffer("ChainingModeGCM")
        _must(_cng.BCryptSetProperty(self.way, "ChainingMode", mode, ctypes.sizeof(mode), 0))
        _must(_cng.BCryptGenerateSymmetricKey(self.way, ctypes.byref(self.key), None, 0, key, len(key), 0))

    def _work(self, how, data, nonce, tag):
        info = _Info(cbSize=ctypes.sizeof(_Info), dwInfoVersion=1, pbNonce=nonce, cbNonce=len(nonce), pbTag=ctypes.cast(tag, ctypes.c_void_p), cbTag=TAG)
        out, size = ctypes.create_string_buffer(max(1, len(data))), wintypes.ULONG()
        return how(self.key, data, len(data), ctypes.byref(info), None, 0, out, len(data), ctypes.byref(size), 0), out.raw[:size.value]

    def close(self, data):
        nonce, tag = os.urandom(NONCE), ctypes.create_string_buffer(TAG)
        status, out = self._work(_cng.BCryptEncrypt, data, nonce, tag)
        _must(status)
        return nonce + out + tag.raw

    def open(self, data):
        if len(data) < NONCE + TAG:
            raise Broken("Too short.")
        status, out = self._work(_cng.BCryptDecrypt, data[NONCE:-TAG], data[:NONCE], ctypes.create_string_buffer(data[-TAG:], TAG))
        if status:
            raise Broken("It was changed on the way, or locked with another key.")
        return out
