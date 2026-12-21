"""Accept only MCP messages over the launcher's local socket."""
import socket
import sys

sys.path.insert(0, "/app")
from server import Server, serve

if __name__ == "__main__":
    server = Server()
    with socket.socket(fileno=int(sys.argv[1])) as listener:
        while True:
            conn, _ = listener.accept()
            with conn:
                try:
                    with conn.makefile("rb") as source, conn.makefile("wb") as target:
                        serve(server, source, target)
                except OSError:
                    continue
