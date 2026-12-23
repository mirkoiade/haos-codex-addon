"""Start the HA reader and tunnel under different Linux identities."""
import json
import os
import re
import socket
import subprocess
from pathlib import Path

CLIENT = 10001
READER = 10002
SOCKET = "/run/green.sock"


def prepare_web_dirs(root=Path("/config")):
    # Only dedicated directories are assigned to the reader.
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Invalid config root")
    www=root/"www"
    if www.is_symlink():
        raise ValueError("Unsafe www")
    if not www.exists():
        www.mkdir(mode=0o755)
        os.chmod(www,0o755)
    for path,mode in ((www/"casa-premium",0o755),(root/".casa-web-backups",0o700)):
        if path.is_symlink():
            raise ValueError("Unsafe web directory")
        path.mkdir(mode=mode,exist_ok=True)
        if not path.is_dir():
            raise ValueError("Invalid web directory")
        os.chown(path,READER,READER)
        os.chmod(path,mode)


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
    pmu_token = conf.get("pmu_access_token", "").strip()
    if pmu_token and not re.fullmatch(r"[A-Za-z0-9._~-]{16,4096}", pmu_token):
        raise ValueError
    os.umask(0o077)
    base = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/tmp", "PYTHONDONTWRITEBYTECODE": "1"}
    admin_enabled = conf.get("house_admin") is True
    if admin_enabled:
        backup = Path("/data/casa-premium-admin")
        backup.mkdir(mode=0o700, exist_ok=True)
        os.chown(backup, READER, READER)
        os.chmod(backup, 0o700)
    if admin_enabled and conf.get("house_advanced") is True:
        prepare_web_dirs()
    with socket.socket(socket.AF_UNIX) as sock:
        Path(SOCKET).unlink(missing_ok=True)
        sock.bind(SOCKET)
        os.chown(SOCKET, CLIENT, CLIENT)
        os.chmod(SOCKET, 0o600)
        sock.listen(1)
        subprocess.Popen(["/usr/local/bin/python3", "-I", "-B", "/app/broker.py", str(sock.fileno())],
                         pass_fds=(sock.fileno(),), user=READER, group=READER, extra_groups=[],
                         env={**base, "SUPERVISOR_TOKEN": token, "EM0_ENTITY": entity,
                              "HOUSE_ADVANCED": "1" if admin_enabled and conf.get("house_advanced") is True else "0", "HOUSE_ADMIN": "1" if admin_enabled else "0", "HOUSE_READONLY": "1" if conf.get("house_readonly") is True else "0",
                              "PMU_ACCESS_TOKEN": pmu_token})
    os.setgroups([])
    os.setgid(CLIENT)
    os.setuid(CLIENT)
    os.execve("/usr/bin/tunnel-client", ["tunnel-client", "run"], {
        **base, "CONTROL_PLANE_API_KEY": key, "CONTROL_PLANE_TUNNEL_ID": tunnel,
        "MCP_COMMAND": "/app/relay.py", "HEALTH_LISTEN_ADDR": "127.0.0.1:8080",
        "LOG_FORMAT": "struct-text", "LOG_LEVEL": "warn", "MCP_STDIO_FAILURE_POLICY": "exit"})


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("Check local options, supervisor access and client installation") from None
