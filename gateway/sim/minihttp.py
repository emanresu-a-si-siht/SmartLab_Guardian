"""Small fixed-route HTTP server shared with the desktop bench."""
import asyncio
import json
try:
    import binascii
except ImportError:
    import ubinascii as binascii

REASONS = {200:"OK", 202:"Accepted", 400:"Bad Request", 401:"Unauthorized", 403:"Forbidden",
           404:"Not Found", 405:"Method Not Allowed", 409:"Conflict", 413:"Too Large", 503:"Unavailable"}

def json_response(code, data):
    return code, "application/json; charset=utf-8", json.dumps(data).encode()

async def read_headers(reader):
    buf = bytearray()
    # Do not let a long unterminated line consume the whole MCU heap.
    while len(buf) < 3072:
        char = await reader.read(1)
        if not char:
            raise ValueError("incomplete_headers")
        buf.extend(char)
        if len(buf) >= 4 and buf[-4:] == b"\r\n\r\n":
            break
    else:
        raise ValueError("headers_too_large")
    rows = bytes(buf).decode().split("\r\n")
    method, target, _ = rows[0].split(" ")
    headers = {}
    for line in rows[1:]:
        if line:
            key, value = line.split(":", 1)
            headers[key.lower().strip()] = value.strip()
    return method, target, headers

async def read_json(reader, headers):
    n = int(headers.get("content-length", 0))
    if n <= 0 or n > 2048:
        raise ValueError("invalid_body_size")
    return json.loads((await asyncio.wait_for(reader.readexactly(n), 5)).decode())

async def serve(handler, host, port):
    async def connection(reader, writer):
        try:
            try:
                method, target, headers = await asyncio.wait_for(read_headers(reader), 5)
                result = await handler(method, target, headers, reader)
            except (ValueError, KeyError, TypeError, OSError, EOFError, asyncio.TimeoutError) as exc:
                result = json_response(400, {"error":str(exc)[:90]})
            code, mime, body = result
            head = ("HTTP/1.0 %d %s\r\nContent-Type: %s\r\nContent-Length: %d\r\n"
                    "Cache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nConnection: close\r\n\r\n")
            writer.write((head % (code, REASONS[code], mime, len(body))).encode())
            writer.write(body)
            await writer.drain()
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass
    return await asyncio.start_server(connection, host, port)
