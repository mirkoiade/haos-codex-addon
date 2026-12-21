import json
import subprocess
import sys
import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
import server as s
import launch

NOW = datetime.now(timezone.utc)
s.ENTITY = "sensor.example_em0_power"
DATA = dict(entity_id=s.ENTITY, state="0.5167", attributes={"unit_of_measurement": "kW"},
            last_updated=NOW.isoformat())
CALL = dict(jsonrpc="2.0", id=1, method="tools/call", params={"name": "read_em0_power"})


class Tests(unittest.TestCase):
    def test_units(self):
        self.assertAlmostEqual(s.convert(DATA, NOW)["power_w"], 516.7)
        for n in ("0", "-2"):
            d = s.convert(dict(DATA, state=n, attributes={"unit_of_measurement": "W"}), NOW)
            self.assertEqual((d["power_w"], d["quality"]), (float(n), "valid"))

    def test_bad_values(self):
        for changes in [dict(state=v) for v in ("NaN", "inf", "unknown", "unavailable", None, True)] + [
                dict(attributes={}), dict(entity_id="other"), dict(last_updated="bad"),
                dict(last_updated=(NOW + timedelta(minutes=5)).isoformat())]:
            self.assertIsNone(s.convert(dict(DATA, **changes), NOW)["power_w"])

    def test_age(self):
        later = NOW + timedelta(seconds=121)
        self.assertTrue(s.convert(DATA, later)["stale"])
        self.assertFalse(s.convert(dict(DATA, last_reported=later.isoformat()), later)["stale"])

    @patch("server.read")
    def test_denials(self, read):
        for p in ({"name": "restart"}, dict(CALL["params"], arguments={"entity_id": "other"}),
                  dict(CALL["params"], arguments=None), dict(CALL["params"], service="off")):
            self.assertIn("error", s.Server().handle(dict(CALL, params=p)))
        read.assert_not_called()

    @patch("server.read", return_value=s.result("unavailable"))
    def test_limit(self, read):
        server = s.Server()
        for _ in range(13):
            r = server.handle(CALL)
        self.assertIn("rate_limited", str(r))
        self.assertEqual(read.call_count, 12)

    @patch("server.Path.read_text", return_value="placeholder")
    @patch("server.HTTPConnection")
    def test_request(self, http, token):
        conn = http.return_value
        resp = conn.getresponse.return_value
        resp.status = 200
        resp.read.return_value = json.dumps(DATA).encode()
        self.assertEqual(s.read()["quality"], "valid")
        self.assertEqual(conn.request.call_args.args, ("GET", "/core/api/states/" + s.ENTITY))
        for status in (401, 403, 302):
            resp.status = status
            self.assertIsNone(s.read()["power_w"])
        conn.request.side_effect = TimeoutError
        self.assertEqual(s.read()["quality"], "timeout")
        self.assertEqual(conn.request.call_count, 6)

    def test_stdio(self):
        lines = [dict(CALL, method="initialize"), dict(jsonrpc="2.0", method="notifications/initialized"),
                 dict(CALL, method="tools/list"), dict(CALL, method="resources/read")]
        stream = "bad\n" + "\n".join(map(json.dumps, lines)) + "\n"
        run = subprocess.run([sys.executable, "server.py"], input=stream, text=True,
                             capture_output=True, timeout=5, check=True)
        a, b, c, d = map(json.loads, run.stdout.splitlines())
        self.assertEqual(a["error"]["code"], -32700)
        self.assertIn("capabilities", b["result"])
        self.assertEqual(c["result"]["tools"], [s.TOOL])
        self.assertEqual(d["error"]["code"], -32601)

    @patch("launch.os.execve")
    @patch("launch.Path.read_text", return_value='{"tunnel_id":"","runtime_key":""}')
    @patch.dict("launch.os.environ", SUPERVISOR_TOKEN="placeholder")
    def test_empty_config(self, _, execute):
        with self.assertRaises(ValueError):
            launch.main()
        execute.assert_not_called()
