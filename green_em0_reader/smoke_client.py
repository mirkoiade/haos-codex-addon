#!/usr/local/bin/python3
"""CI substitute for the tunnel. Never included in the application image."""
import json
import os
from pathlib import Path
import subprocess

assert os.geteuid() == 10001
assert "SUPERVISOR_TOKEN" not in os.environ
assert not Path("/run/em0/token").exists()
requests = [{"jsonrpc":"2.0","id":1,"method":"tools/list"},
            {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"restart"}}]
for _ in range(2):
    run = subprocess.run([os.environ["MCP_COMMAND"]], input="".join(json.dumps(r)+"\n" for r in requests),
                         text=True, capture_output=True, timeout=10, check=True)
    listing, denied = map(json.loads, run.stdout.splitlines())
    assert {t["name"] for t in listing["result"]["tools"]} == {"read_em0_power", "home_audit_summary", "home_presence_audit", "home_dashboard_layout", "home_states", "home_inventory", "home_history", "home_statistics", "home_rule", "home_dashboard", "home_system", "home_pmu_agenda"}
    assert all(t["annotations"]["readOnlyHint"] for t in listing["result"]["tools"])
    assert denied["error"]["code"] == -32602
    assert "fixture" not in run.stdout
print("UID, profile, relay reconnect and service rejection OK")
