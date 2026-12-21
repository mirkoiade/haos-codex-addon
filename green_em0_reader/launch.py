"""Start one tunnel client. Pass no supervisor environment to it."""
import json
import os
import re
from pathlib import Path


def main():
    conf = json.loads(Path("/data/options.json").read_text())
    tunnel = conf["tunnel_id"].strip()
    key = conf["runtime_key"].strip()
    token = os.environ["SUPERVISOR_TOKEN"].strip()
    if not re.fullmatch(r"tunnel_[a-zA-Z0-9_-]+", tunnel) or not key or not token:
        raise ValueError
    entity = conf.get("em0_entity", "").strip()
    if not re.fullmatch(r"sensor\.[a-z0-9_]{1,150}", entity):
        raise ValueError
    os.umask(0o077)
    directory = Path("/run/em0")
    directory.mkdir(mode=0o700, exist_ok=True)
    (directory / "token").write_text(token)
    (directory / "entity").write_text(entity)
    marker = directory / "house"
    marker.unlink(missing_ok=True)
    if conf.get("house_readonly") is True:
        marker.touch()
    os.execve("/usr/bin/tunnel-client", ["tunnel-client", "run"], {
        "PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/tmp",
        "CONTROL_PLANE_API_KEY": key, "CONTROL_PLANE_TUNNEL_ID": tunnel,
        "MCP_COMMAND": "/app/server.py", "HEALTH_LISTEN_ADDR": "127.0.0.1:8080",
        "LOG_LEVEL": "warn", "MCP_STDIO_FAILURE_POLICY": "exit"})


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("Check local options, supervisor access and client installation") from None
