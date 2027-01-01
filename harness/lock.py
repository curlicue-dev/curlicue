"""Locks messages between this PC and a phone, so that the server between them cannot read or change them.

AES-256-GCM of Windows itself (CNG), because Python brings no such lock along. The same format as in the browser of the phone
(cloud/site/phone.js): 12 random bytes, the locked text, and 16 bytes that show whether something was changed on the way."""
import base64
import ctypes
import hashlib
import hmac
import os
import struct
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


# ---------------------------------------------------------------- a key for one page alone, when others know the code too
_cng.BCryptGenerateKeyPair.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), wintypes.ULONG, wintypes.ULONG]
_cng.BCryptFinalizeKeyPair.argtypes = [ctypes.c_void_p, wintypes.ULONG]
_cng.BCryptExportKey.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_char_p, wintypes.ULONG, ctypes.POINTER(wintypes.ULONG), wintypes.ULONG]
_cng.BCryptImportKeyPair.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p), ctypes.c_char_p, wintypes.ULONG, wintypes.ULONG]
_cng.BCryptSecretAgreement.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), wintypes.ULONG]
_cng.BCryptDeriveKey.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_char_p, wintypes.ULONG, ctypes.POINTER(wintypes.ULONG), wintypes.ULONG]
_cng.BCryptDestroySecret.argtypes = [ctypes.c_void_p]
_cng.BCryptCloseAlgorithmProvider.argtypes = [ctypes.c_void_p, wintypes.ULONG]


class Half:
    """One half of an ECDH agreement (P-256). Each side shows its public half, and both get the same key, which nobody who listens can work out."""

    def __init__(self):
        self.way, self.key = ctypes.c_void_p(), ctypes.c_void_p()
        _must(_cng.BCryptOpenAlgorithmProvider(ctypes.byref(self.way), "ECDH_P256", None, 0))
        _must(_cng.BCryptGenerateKeyPair(self.way, ctypes.byref(self.key), 256, 0))
        _must(_cng.BCryptFinalizeKeyPair(self.key, 0))
        out, size = ctypes.create_string_buffer(72), wintypes.ULONG()
        _must(_cng.BCryptExportKey(self.key, None, "ECCPUBLICBLOB", out, 72, ctypes.byref(size), 0))
        self.public = b"\x04" + out.raw[8:72]

    def agree(self, other):
        """The common key with the owner of this public half (65 bytes). Windows refuses one that is not on the curve."""
        if len(other) != 65 or other[0] != 4:
            raise Broken("That is not a public key.")
        theirs, secret, size, out = ctypes.c_void_p(), ctypes.c_void_p(), wintypes.ULONG(), ctypes.create_string_buffer(32)
        blob = struct.pack("<II", 0x314B4345, 32) + other[1:]
        if _cng.BCryptImportKeyPair(self.way, None, "ECCPUBLICBLOB", ctypes.byref(theirs), blob, len(blob), 0):
            raise Broken("That is not a public key.")
        try:
            _must(_cng.BCryptSecretAgreement(self.key, theirs, ctypes.byref(secret), 0))
            try:
                _must(_cng.BCryptDeriveKey(secret, "TRUNCATE", None, out, 32, ctypes.byref(size), 0))
            finally:
                _cng.BCryptDestroySecret(secret)
        finally:
            _cng.BCryptDestroyKey(theirs)
        return part(out.raw[:32][::-1], "curlicue for this page alone")      # Windows gives the last byte first

    def done(self):
        _cng.BCryptDestroyKey(self.key)
        _cng.BCryptCloseAlgorithmProvider(self.way, 0)


def seal(public, data):
    """{pub, sealed}: only the owner of the public half can open it."""
    half = Half()
    try:
        return {"pub": letters(half.public), "sealed": letters(Lock(half.agree(public)).close(data))}
    finally:
        half.done()


def number(public):
    """Four digits that a phone and this PC both show, so that somebody can tell two phones apart."""
    return f"{int.from_bytes(hashlib.sha256(public).digest()[:4]) % 10000:04}"
