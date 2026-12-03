"""Write the private board configuration to a running PlatformIO node over USB."""
import argparse
import json
import time
from pathlib import Path
import serial

def configure(port, config):
    data = json.dumps(config, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    if len(data) + 11 > 3072:
        raise ValueError("configuration exceeds serial line capacity")
    with serial.Serial(port, 115200, timeout=0.4, write_timeout=2) as link:
        time.sleep(2)
        until = time.monotonic() + 25
        while time.monotonic() < until:
            link.write(b"SLG INFO\n")
            for _ in range(3):
                info = link.readline().decode("ascii", errors="ignore").strip().split()
                if info[:2] != ["SLG", "INFO"] or len(info) != 5:
                    continue
                if info[2] != config["role"]:
                    raise ValueError("connected board role differs from configuration")
                message = b"SLG CONFIG " + data + b"\n"
                for i in range(0, len(message), 32):
                    link.write(message[i:i + 32])
                    link.flush()
                    time.sleep(0.1)
                for _ in range(24):
                    reply = link.readline().strip()
                    if reply == b"SLG CONFIG OK":
                        print("Configured", info[2], info[4])
                        return
                    if reply == b"SLG CONFIG ERROR":
                        raise ValueError("configuration rejected")
                raise TimeoutError("no acknowledgement from board")
        raise TimeoutError("board did not reply to SLG INFO")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", required=True)
    parser.add_argument("--board", type=Path, required=True)
    args = parser.parse_args()
    configure(args.port, json.loads(args.board.read_text(encoding="utf8")))
