#!/usr/local/bin/python3
"""Read-only stdio MCP server for Green."""
import json
import house
import admin
import advanced
import math
import sys
import time
from collections import deque
from datetime import datetime, timezone
from http.client import HTTPConnection, HTTPException
import os

ENTITY = os.environ.get("EM0_ENTITY", "")
TOOL = {"name": "read_em0_power", "description": "EM0 power in W. Only quality valid is current.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": True, "openWorldHint": False}}
VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
LIMIT = 65536


def result(quality, watts=None, stamp=None, basis=None):
    return dict(schema_version="1.0", source="EM0", power_w=watts, measured_at=stamp,
                timestamp_basis=basis, available=watts is not None,
                stale=quality != "valid", quality=quality)


def convert(data, now):
    if not isinstance(data, dict) or data.get("entity_id") != ENTITY:
        return result("invalid_source")
    value = data.get("state")
    if value in ("unknown", "unavailable", None):
        return result("unavailable")
    attrs = data.get("attributes")
    unit = attrs.get("unit_of_measurement") if isinstance(attrs, dict) else None
    if unit not in ("W", "kW"):
        return result("invalid_unit")
    if type(value) not in (str, float, int):
        return result("invalid_value")
    try:
        watts = float(value) * (1000 if unit == "kW" else 1)
        if not math.isfinite(watts):
            return result("invalid_value")
    except (ValueError, OverflowError):
        return result("invalid_value")
    basis = "last_reported" if data.get("last_reported") else "last_updated"
    try:
        stamp = datetime.fromisoformat(data.get(basis))
        age = (now - stamp).total_seconds()
        if age < -5:
            return result("invalid_timestamp")
    except (TypeError, ValueError, OverflowError):
        return result("invalid_timestamp")
    return result("stale" if age > 120 else "valid", watts, stamp.isoformat(), basis)


def read():
    if not ENTITY:
        return result("not_configured")
    try:
        token = os.environ.get("SUPERVISOR_TOKEN", "").strip()
        if not token:
            return result("access_denied")
    except OSError:
        return result("access_denied")
    for attempt in range(2):
        conn = HTTPConnection("supervisor", timeout=5)
        try:
            conn.request("GET", "/core/api/states/" + ENTITY,
                         headers={"Authorization": "Bearer " + token})
            resp = conn.getresponse()
            if resp.status in (401, 403):
                return result("access_denied")
            if resp.status >= 500 and not attempt:
                continue
            if resp.status != 200:
                return result("unavailable")
            body = resp.read(LIMIT + 1)
            if len(body) > LIMIT:
                return result("invalid_response")
            return convert(json.loads(body), datetime.now(timezone.utc))
        except (ValueError, RecursionError):
            return result("invalid_response")
        except (OSError, HTTPException) as exc:
            if attempt:
                return result("timeout" if isinstance(exc, TimeoutError) else "unavailable")
        finally:
            conn.close()


def error(i, code, message):
    return {"jsonrpc": "2.0", "id": i, "error": {"code": code, "message": message}}


class Server:
    def __init__(self):
        self.calls = deque()
        self.expanded = os.environ.get("HOUSE_READONLY") == "1"
        self.admin = os.environ.get("HOUSE_ADMIN") == "1"
        self.advanced = advanced.enabled()

    def handle(self, msg):
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
            return error(None, -32600, "Invalid request")
        if "id" not in msg:
            return
        i = msg["id"]
        if type(i) not in (int, str):
            return error(None, -32600, "Invalid id")
        method, p = msg["method"], msg.get("params", {})
        if not isinstance(p, dict):
            return error(i, -32602, "Invalid params")
        if method == "initialize":
            version = p.get("protocolVersion")
            out = {"protocolVersion": version if version in VERSIONS else VERSIONS[0],
                   "capabilities": {"tools": {}},
                   "serverInfo": {"name": "green-em0", "version": "0.7.2"}}
        elif method == "ping":
            out = {}
        elif method == "tools/list":
            out = {"tools": [TOOL] + (house.TOOLS if self.expanded else []) + (admin.TOOLS if self.admin else []) + (advanced.TOOLS if self.advanced else [])}
        elif method == "tools/call":
            name, args = p.get("name"), p.get("arguments", {})
            if not isinstance(name, str):
                return error(i, -32602, "Invalid tool or arguments")
            em0 = name == TOOL["name"] and args == {}
            advanced_call = self.advanced and advanced.valid(name,args)
            admin_call = self.admin and admin.valid(name, args)
            if (not (em0 or advanced_call or admin_call or self.expanded and house.valid(name, args))
                    or set(p) - {"name", "arguments", "_meta"}):
                return error(i, -32602, "Invalid tool or arguments")
            now = time.monotonic()
            while self.calls and self.calls[0] <= now - 60:
                self.calls.popleft()
            if len(self.calls) >= 12:
                data = result("rate_limited") if em0 else {"quality": "rate_limited", "retry_after_seconds": max(1, math.ceil(60 - (now - self.calls[0])))}
            else:
                self.calls.append(now)
                try:
                    data = read() if em0 else advanced.run(name,args) if advanced_call else admin.run(name,args) if admin_call else house.run(name, args)
                except PermissionError as exc:
                    data = {"quality": "access_denied"}
                    category = "filesystem_permission" if exc.errno in (1, 13, 30) else "authorization_or_other"
                    print("MCP permission failure: " + name + " / " + category, file=sys.stderr, flush=True)
                except TimeoutError:
                    data = {"quality": "timeout"}
                except Exception as exc:
                    data = {"quality": "query_failed", "operation": name, "error_type": type(exc).__name__}
                    print("MCP operation failed: " + name + " / " + type(exc).__name__, file=sys.stderr, flush=True)
            out = {"content": [{"type": "text", "text": json.dumps(data)}],
                   "isError": data.get("quality","valid") != "valid"}
        else:
            return error(i, -32601, "Method not found")
        return {"jsonrpc": "2.0", "id": i, "result": out}


def serve(server, source, target):
    while line := source.readline(LIMIT + 1):
        try:
            if len(line) > LIMIT:
                while line and not line.endswith(b"\n"):
                    line = source.readline(LIMIT + 1)
                raise ValueError
            response = server.handle(json.loads(line))
        except (ValueError, RecursionError):
            response = error(None, -32700, "Parse error")
        except Exception:
            response = error(None, -32603, "Internal error")
        if response:
            target.write(json.dumps(response).encode() + b"\n")
            target.flush()


if __name__ == "__main__":
    serve(Server(), sys.stdin.buffer, sys.stdout.buffer)
