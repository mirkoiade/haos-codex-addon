#!/usr/local/bin/python3
"""Bridge stdin/stdout to a fixed local socket, without HA credentials."""
import os
import socket
import sys
import threading


def send(sock):
    try:
        while data := os.read(0, 16384):
            sock.sendall(data)
        sock.shutdown(socket.SHUT_WR)
    except OSError:
        return


if __name__ == "__main__":
    with socket.socket(socket.AF_UNIX) as sock:
        sock.connect("/run/green.sock")
        threading.Thread(target=send, args=(sock,), daemon=True).start()
        while data := sock.recv(16384):
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()
