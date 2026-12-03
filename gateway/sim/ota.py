"""Authenticated image manifest and streaming A/B slot writer."""
import hashlib
import binascii
import asyncio

def sign(key, version, size, digest):
    # HMAC-SHA256, written with hashlib to work on stock MicroPython.
    key = key.encode()
    if len(key) > 64:
        key = hashlib.sha256(key).digest()
    key += b"\x00" * (64 - len(key))
    msg = ("SmartLab-PlatformIO-Control|%s|%d|%s" % (version, size, digest)).encode()
    inner = hashlib.sha256(bytes(x ^ 0x36 for x in key) + msg).digest()
    return binascii.hexlify(hashlib.sha256(bytes(x ^ 0x5c for x in key) + inner).digest()).decode()

def same(a, b):
    if len(a) != len(b):
        return False
    diff = 0
    for i in range(len(a)):
        diff |= ord(a[i]) ^ ord(b[i])
    return diff == 0

def version_tuple(value):
    parts = value.split(".")
    if len(parts) != 3 or not all(n.isdigit() and len(n)<=3 for n in parts):
        raise ValueError("version")
    return tuple(int(n) for n in parts)

def validate(headers, current, secret, capacity):
    version = headers.get("x-version","")
    digest = headers.get("x-sha256","")
    size = int(headers.get("content-length",0))
    if version_tuple(version) <= version_tuple(current) or not (256 <= size <= capacity):
        raise ValueError("version_or_size")
    if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
        raise ValueError("sha256")
    if not same(sign(secret, version, size, digest), headers.get("x-manifest","")):
        raise ValueError("manifest_signature")
    return size, digest

async def write_app(reader, slot, size, digest):
    hasher = hashlib.sha256()
    offset = 0
    while offset < size:
        take = min(4096, size-offset)
        chunk = await asyncio.wait_for(reader.readexactly(take), 12)
        # ESP image header: magic and chip_id 9 (ESP32-S3) at offsets 12..13.
        if offset == 0 and (chunk[0] != 0xe9 or chunk[12:14] != b"\x09\x00"):
            raise ValueError("wrong_image")
        hasher.update(chunk)
        slot.writeblocks(offset // 4096, chunk + b"\xff" * (4096-take))
        offset += take
    if binascii.hexlify(hasher.digest()).decode() != digest:
        raise ValueError("checksum_mismatch")
    slot.set_boot()
