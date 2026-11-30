#!/usr/bin/env python3
"""Minimal QMP client: qmp.py SOCKET COMMAND [JSON-ARGS]

    qmp.py /tmp/qmp.sock screendump '{"filename": "/tmp/s.ppm"}'
    qmp.py /tmp/qmp.sock system_powerdown
    qmp.py /tmp/qmp.sock send-key '{"keys":[{"type":"qcode","data":"ret"}]}'
"""
import json
import socket
import sys


def qmp(sock_path, cmd, args=None):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(20)
    s.connect(sock_path)
    f = s.makefile("rw")
    json.loads(f.readline())                         # greeting
    f.write(json.dumps({"execute": "qmp_capabilities"}) + "\n")
    f.flush()
    json.loads(f.readline())
    msg = {"execute": cmd}
    if args:
        msg["arguments"] = args
    f.write(json.dumps(msg) + "\n")
    f.flush()
    while True:
        r = json.loads(f.readline())
        if "return" in r or "error" in r:
            s.close()
            return r


if __name__ == "__main__":
    r = qmp(sys.argv[1], sys.argv[2], json.loads(sys.argv[3]) if len(sys.argv) > 3 else None)
    print(json.dumps(r))
    sys.exit(1 if "error" in r else 0)
