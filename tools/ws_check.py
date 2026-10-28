import base64
import json
import os
import socket
import struct
import sys
import time

USAGE = "usage: ws_check.py [topic] [host] [port] [seconds]"


def recv_frame(sock, state):
    def recv_exact(n):
        while len(state["buf"]) < n:
            chunk = sock.recv(65536)
            if not chunk:
                raise EOFError("connection closed")
            state["buf"] += chunk
        out = state["buf"][:n]
        state["buf"] = state["buf"][n:]
        return out

    b0, b1 = struct.unpack("!BB", recv_exact(2))
    opcode = b0 & 0x0F
    length = b1 & 0x7F
    if length == 126:
        length = struct.unpack("!H", recv_exact(2))[0]
    elif length == 127:
        length = struct.unpack("!Q", recv_exact(8))[0]
    return opcode, recv_exact(length)


def send_text(sock, obj):
    data = json.dumps(obj).encode("utf-8")
    mask = os.urandom(4)
    masked = bytearray(len(data))
    raw = bytearray(data)
    for i in range(len(raw)):
        masked[i] = raw[i] ^ bytearray(mask)[i % 4]
    n = len(data)
    if n < 126:
        header = struct.pack("!BB", 0x81, 0x80 | n)
    elif n < 65536:
        header = struct.pack("!BBH", 0x81, 0x80 | 126, n)
    else:
        header = struct.pack("!BBQ", 0x81, 0x80 | 127, n)
    sock.sendall(header + mask + bytes(masked))


def main():
    topic = sys.argv[1] if len(sys.argv) > 1 else "/scan"
    host = sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1"
    port = int(sys.argv[3]) if len(sys.argv) > 3 else 8765
    seconds = float(sys.argv[4]) if len(sys.argv) > 4 else 4.0

    print("connecting to ws://%s:%d" % (host, port))
    sock = socket.create_connection((host, port), timeout=10)
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    request = (
        "GET / HTTP/1.1\r\n"
        "Host: %s:%d\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        "Sec-WebSocket-Key: %s\r\n"
        "Sec-WebSocket-Version: 13\r\n"
        "Sec-WebSocket-Protocol: foxglove.websocket.v1\r\n"
        "\r\n"
    ) % (host, port, key)
    sock.sendall(request.encode("ascii"))

    state = {"buf": b""}
    while b"\r\n\r\n" not in state["buf"]:
        chunk = sock.recv(4096)
        if not chunk:
            print("FAIL: server closed during handshake")
            return 1
        state["buf"] += chunk
    head, state["buf"] = state["buf"].split(b"\r\n\r\n", 1)
    status = head.split(b"\r\n")[0].decode("ascii", "replace")
    print("handshake: %s" % status)
    if "101" not in status:
        print("FAIL: upgrade rejected")
        return 1
    if b"foxglove.websocket.v1" not in head:
        print("FAIL: server did not accept the foxglove.websocket.v1 subprotocol")
        return 1

    channel = None
    deadline = time.time() + 15
    while channel is None and time.time() < deadline:
        opcode, data = recv_frame(sock, state)
        if opcode != 0x1:
            continue
        message = json.loads(data.decode("utf-8"))
        if message.get("op") == "serverInfo":
            print("server: %s" % message.get("name"))
        elif message.get("op") == "advertise":
            for entry in message["channels"]:
                if entry["topic"] == topic:
                    channel = entry
                    break

    if channel is None:
        print("FAIL: %s was never advertised" % topic)
        return 1
    print("advertised: %s schema=%s encoding=%s channelId=%s"
          % (channel["topic"], channel["schemaName"], channel["encoding"], channel["id"]))

    send_text(sock, {"op": "subscribe",
                     "subscriptions": [{"id": 7, "channelId": channel["id"]}]})

    count = 0
    total = 0
    start = time.time()
    while time.time() - start < seconds:
        try:
            opcode, data = recv_frame(sock, state)
        except (socket.timeout, EOFError):
            break
        if opcode == 0x2 and len(data) >= 13 and bytearray(data)[0] == 1:
            if struct.unpack("<I", data[1:5])[0] == 7:
                count += 1
                total += len(data) - 13
    elapsed = time.time() - start
    sock.close()

    print("received %d messages in %.1fs (%.1f Hz), mean payload %d bytes"
          % (count, elapsed, count / elapsed if elapsed else 0,
             total // count if count else 0))
    if count == 0:
        print("FAIL: no message data received for %s" % topic)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    if "-h" in sys.argv or "--help" in sys.argv:
        print(USAGE)
        sys.exit(0)
    sys.exit(main())
