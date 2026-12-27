"""Validation helpers shared by all modules."""

import hashlib
import ipaddress
import re

EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
MAC_RE = re.compile(r"^([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}$")
BASE58_RE = re.compile(r"^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$")
BECH32_RE = re.compile(r"^bc1[02-9ac-hj-np-z]{11,71}$")
USERNAME_RE = re.compile(r"^[a-zA-Z0-9._-]{2,32}$")
BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def is_valid_email(value):
    return bool(EMAIL_RE.match(value)) if isinstance(value, str) else False


def is_valid_mac(value):
    return bool(MAC_RE.match(value)) if isinstance(value, str) else False


def is_valid_btc(value):
    """Validate a Bitcoin address including its checksum."""
    if not isinstance(value, str):
        return False
    if BECH32_RE.match(value):
        return _bech32_verify_checksum(value)
    if BASE58_RE.match(value):
        return _valid_base58check(value)
    return False


def _valid_base58check(address):
    num = 0
    for char in address:
        num = num * 58 + BASE58_ALPHABET.index(char)
    raw = num.to_bytes(25, "big")
    payload, checksum = raw[:-4], raw[-4:]
    return hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4] == checksum


_BECH32_GEN = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]


def _bech32_polymod(values):
    chk = 1
    for value in values:
        top = chk >> 25
        chk = (chk & 0x1FFFFFF) << 5 ^ value
        for i in range(5):
            chk ^= _BECH32_GEN[i] if ((top >> i) & 1) else 0
    return chk


def _bech32_verify_checksum(address):
    address = address.lower()
    if len(address) > 90:
        return False
    charset = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
    hrp_expanded = [ord(c) >> 5 for c in "bc"] + [0] + [ord(c) & 31 for c in "bc"]
    data = [charset.index(char) for char in address[3:]]
    return _bech32_polymod(hrp_expanded + data) in (1, 0x2BC830A3)


def is_valid_username(value):
    return bool(USERNAME_RE.match(value)) if isinstance(value, str) else False


def is_valid_ipv4(value):
    parts = str(value).split(".")
    if len(parts) != 4:
        return False
    try:
        return all(0 <= int(p) <= 255 for p in parts)
    except ValueError:
        return False


def is_valid_ipv6(value):
    if not isinstance(value, str) or not value or ":" not in value:
        return False
    try:
        ipaddress.IPv6Address(value)
        return True
    except ValueError:
        return False
