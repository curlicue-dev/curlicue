"""Tells a phone that something is done, also while its page is closed.

This PC writes to the message service of the phone's maker (Apple, Google, Mozilla or Microsoft), at the address that the phone was given by it.
The message is empty: which PC it is for, what was asked and what came of it do not leave this PC. The service wants to see that every
message comes from the same sender, so each one is signed (VAPID, ES256) with a key that Windows makes and that stays here."""
import ctypes
import hashlib
import json
import struct
import time
import urllib.error
import urllib.request
from ctypes import wintypes
from urllib.parse import urlsplit

from harness import trust
from harness.lock import _cng, _must, from_letters, letters

SERVICES = ("push.apple.com", "googleapis.com", "push.services.mozilla.com", "notify.windows.com")
PUBLIC, SECRET = 0x31534345, 0x32534345      # how Windows marks the two kinds of keys
WHO = "https://curlicue.dev"

_cng.BCryptGenerateKeyPair.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), wintypes.ULONG, wintypes.ULONG]
_cng.BCryptFinalizeKeyPair.argtypes = [ctypes.c_void_p, wintypes.ULONG]
_cng.BCryptExportKey.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_char_p, wintypes.ULONG, ctypes.POINTER(wintypes.ULONG), wintypes.ULONG]
_cng.BCryptImportKeyPair.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p), ctypes.c_char_p, wintypes.ULONG, wintypes.ULONG]
_cng.BCryptSignHash.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p, wintypes.ULONG, ctypes.c_char_p, wintypes.ULONG, ctypes.POINTER(wintypes.ULONG), wintypes.ULONG]
_cng.BCryptVerifySignature.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p, wintypes.ULONG, ctypes.c_char_p, wintypes.ULONG, wintypes.ULONG]
_cng.BCryptCloseAlgorithmProvider.argtypes = [ctypes.c_void_p, wintypes.ULONG]


class Gone(OSError):
    """The phone does not want messages any more."""


def _way():
    way = ctypes.c_void_p()
    _must(_cng.BCryptOpenAlgorithmProvider(ctypes.byref(way), "ECDSA_P256", None, 0))
    return way


def new_key():
    """96 bytes in letters: the public key, and then the secret one."""
    way, key, size, out = _way(), ctypes.c_void_p(), wintypes.ULONG(), ctypes.create_string_buffer(104)
    try:
        _must(_cng.BCryptGenerateKeyPair(way, ctypes.byref(key), 256, 0))
        try:
            _must(_cng.BCryptFinalizeKeyPair(key, 0))
            _must(_cng.BCryptExportKey(key, None, "ECCPRIVATEBLOB", out, 104, ctypes.byref(size), 0))
        finally:
            _cng.BCryptDestroyKey(key)
    finally:
        _cng.BCryptCloseAlgorithmProvider(way, 0)
    return letters(out.raw[8:104])


def public(key):
    """The part that the phone hands to its service."""
    return letters(b"\x04" + from_letters(key)[:64])


def sign(key, text):
    way, made, size, out = _way(), ctypes.c_void_p(), wintypes.ULONG(), ctypes.create_string_buffer(64)
    blob, digest = struct.pack("<II", SECRET, 32) + from_letters(key), hashlib.sha256(text).digest()
    try:
        _must(_cng.BCryptImportKeyPair(way, None, "ECCPRIVATEBLOB", ctypes.byref(made), blob, len(blob), 0))
        try:
            _must(_cng.BCryptSignHash(made, None, digest, 32, out, 64, ctypes.byref(size), 0))
        finally:
            _cng.BCryptDestroyKey(made)
    finally:
        _cng.BCryptCloseAlgorithmProvider(way, 0)
    return out.raw


def signed(key, text, sign):
    """Did the owner of this public key (64 bytes in letters) sign the text?"""
    way, made = _way(), ctypes.c_void_p()
    blob, digest = struct.pack("<II", PUBLIC, 32) + from_letters(key), hashlib.sha256(text).digest()
    try:
        if len(blob) != 72 or len(sign) != 64 or _cng.BCryptImportKeyPair(way, None, "ECCPUBLICBLOB", ctypes.byref(made), blob, len(blob), 0):
            return False                                         # not a key at all
        try:
            return _cng.BCryptVerifySignature(made, None, digest, 32, sign, 64, 0) == 0
        finally:
            _cng.BCryptDestroyKey(made)
    finally:
        _cng.BCryptCloseAlgorithmProvider(way, 0)


def allowed(address):
    """Only the services of the makers of browsers: the address comes from a phone, and this PC must not be sent anywhere else."""
    try:
        parts = urlsplit(address)
        host = parts.hostname or ""
        return len(address) < 1000 and address.isascii() and parts.scheme == "https" and parts.port in (None, 443) and not parts.username and any(host == s or host.endswith("." + s) for s in SERVICES)
    except ValueError:
        return False


def ticket(key, address, now=None):
    parts = urlsplit(address)
    said = {"aud": f"{parts.scheme}://{parts.netloc}", "exp": int(now or time.time()) + 12 * 3600, "sub": WHO}
    text = ".".join(letters(json.dumps(d, separators=(",", ":")).encode()) for d in ({"typ": "JWT", "alg": "ES256"}, said))
    return f"{text}.{letters(sign(key, text.encode()))}"


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


def send(key, address, wait=15):
    """An empty message. The phone shows its own words for it."""
    if not allowed(address):
        raise Gone("Not a message service.")
    ask = urllib.request.Request(address, data=b"", method="POST", headers={"TTL": "3600", "Urgency": "high", "Topic": "done", "Authorization": f"vapid t={ticket(key, address)}, k={public(key)}", "User-Agent": "curlicue"})
    try:
        with urllib.request.build_opener(_Stay, trust.Checked).open(ask, timeout=wait):
            pass
    except urllib.error.HTTPError as error:
        error.close()
        if error.code in (404, 410):
            raise Gone("The phone does not want messages any more.") from None
        raise OSError(f"The message service said {error.code}.") from None
