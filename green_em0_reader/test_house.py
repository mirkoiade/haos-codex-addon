import json
import unittest
from unittest.mock import patch
import house
from server import Server

SPAN = dict(start="2025-01-01T00:00:00Z",end="2025-01-01T01:00:00Z")


class House(unittest.TestCase):
    def setUp(self):
        self.s = Server()
        self.s.expanded = True

    def call(self,name,**args):
        return self.s.handle(dict(jsonrpc="2.0",id=2,method="tools/call",
                                  params=dict(name=name,arguments=args)))

    @patch("house.query")
    def test_isolation(self,q):
        self.s.expanded = False
        self.assertIn("error",self.call("home_states"))
        self.s.expanded = True
        for n,a in [("home_states",dict(offset=True)),("home_states",dict(service="restart")),
                    ("home_rule",dict(entity_id="script.x/../../")),("home_dashboard",dict(path="../")),
                    ("home_inventory",dict(kind="backup/delete")),("home_restart",{})]:
            self.assertIn("error",self.call(n,**a))
        q.assert_not_called()

    def test_write_guard(self):
        for op in ("call_service","lovelace/config/save","backup/delete","execute_script"):
            with self.assertRaises(ValueError):
                house.query(op)
        with self.assertRaises(ValueError):
            house._wire("raw/arbitrary_operation")

    @patch("house.query")
    def test_presence(self,q):
        q.return_value=[dict(entity_id="person.test",state="private_zone",attributes=dict(latitude=41,longitude=12)),
                        dict(entity_id="camera.x",state="private",attributes=dict(access_token="private")),
                        dict(entity_id="sensor.secret",state="private")]
        r=str(self.call("home_states"))
        self.assertIn("away",r)
        self.assertNotIn("private",r)
        self.assertNotIn("latitude",r)

    @patch("house.query")
    def test_inventory(self,q):
        for kind in house.REG:
            q.return_value=[dict(name="device",message="private",connections=["private"],count=3)]*55
            r=house.run("home_inventory",dict(kind=kind))
            self.assertEqual(r["next_offset"],50)
            self.assertNotIn("private",str(r))
            self.assertEqual(len(house.run("home_inventory",dict(kind=kind,offset=50))["items"]),5)

    @patch("house.query")
    def test_config(self,q):
        config=dict(views=[dict(cards=[dict(type="entity",entity="sensor.x",content="private")])])
        q.return_value=config
        r=str(self.call("home_dashboard",path="home-premium"))
        self.assertIn("sensor.x",r)
        self.assertNotIn("private",r)
        q.return_value=dict(config=dict(actions=[dict(action="light.turn_on",data=dict(password="private"),
                                                     target=dict(entity_id=["light.a"]))]))
        for entity in ("automation.a","script.x"):
            r=str(self.call("home_rule",entity_id=entity))
            self.assertIn("light.a",r)
            self.assertNotIn("private",r)

    @patch("house.query")
    def test_series(self,q):
        q.return_value={"sensor.x":[dict(s="0",lu=42,attributes="private")]}
        self.assertEqual(house.run("home_history",dict(SPAN,entity_id="sensor.x"))["items"],[dict(state="0",updated=42)])
        q.return_value={"sensor.x":[dict(start=123,mean=0)]}
        self.assertIn("mean",str(self.call("home_statistics",**SPAN,statistic_id="sensor.x",period="hour")))
        for end in ("2025-02-01T00:00:00Z","2024-01-01T00:00:00Z","bad"):
            self.assertTrue(self.call("home_history",**dict(SPAN,end=end),entity_id="sensor.x")["result"]["isError"])
        self.assertEqual(q.call_count,2)

    @patch("house.query")
    def test_system(self,q):
        q.return_value=dict(version="1",latitude=99)
        self.assertEqual(house.run("home_system",dict(kind="core")),dict(version="1"))
        q.return_value=dict(backups=[dict(size=3,name="private")],agent_errors={"a":"private"})
        r=house.run("home_system",dict(kind="backups"))
        self.assertEqual(r["count"],1)
        self.assertNotIn("private",str(r))
        q.side_effect=PermissionError("private")
        r=self.call("home_states")
        self.assertIn("access_denied",str(r))
        self.assertNotIn("private",str(r))

    @patch.dict("os.environ", SUPERVISOR_TOKEN="fixture")
    @patch("house.connect")
    def test_wire(self,connect):
        ws=connect.return_value.__enter__.return_value
        ws.recv.side_effect=map(json.dumps,[dict(type="auth_required"),dict(type="auth_ok"),
                                             dict(type="result",id=1,success=True,result=[])])
        self.assertEqual(house.query("get_states"),[])
        self.assertEqual(json.loads(ws.send.call_args.args[0]),dict(id=1,type="get_states"))
        self.assertEqual(connect.call_args.args[0],"ws://supervisor/core/websocket")

    def test_long_entities(self):
        e="sensor.samsung_airconditioner_artik051_prac_20k_soggiorno_energia_totale"
        self.assertEqual(house.snapshot(dict(entity_id=e,state="3"))["entity_id"],e)
        self.assertIsNone(house.state("sensor.phone_latitude","41.123"))
        self.assertIsNone(house.safe("Bearer private"))

    def test_expanded_stdio(self):
        msg=dict(jsonrpc="2.0",id=3,method="tools/list")
        tools=self.s.handle(msg)["result"]["tools"]
        self.assertEqual(len(tools),12)
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in tools))
        self.assertTrue(all(not t["inputSchema"]["additionalProperties"] for t in tools))

    @patch("house.query")
    def test_audit_summary(self,q):
        q.side_effect = [[dict(entity_id="light.a",state="unavailable"),dict(entity_id="person.a",state="home")],
                         [dict(entity_id="light.a",platform="shelly",disabled_by="user")],
                         [dict(id="device")]]
        r=house.run("home_audit_summary",{})
        self.assertEqual(r["states"],2)
        self.assertEqual(r["unavailable_by_domain"],{"light":1})
        self.assertEqual(r["disabled_entities"],1)
        self.assertEqual(r["devices_without_area"],1)
        self.assertNotIn("person.a",str(r))

    @patch("house.query")
    def test_presence_audit(self,q):
        q.return_value=[dict(entity_id="person.a",state="private_zone",attributes=dict(source="device_tracker.a",device_trackers=["device_tracker.a"],latitude=41,longitude=12))]
        r=house.run("home_presence_audit",{})["items"][0]
        self.assertEqual(r["state"],"away")
        self.assertEqual(r["source"],"device_tracker.a")
        self.assertNotIn("latitude",r)
        self.assertNotIn("private_zone",str(r))

    @patch("house.query")
    def test_dashboard_layout(self,q):
        q.return_value=dict(views=[dict(title="Home",path="home",cards=[dict(type="entities",entities=["light.a"],content="private",tap_action=dict(service="private"))])])
        r=str(house.run("home_dashboard_layout",{"path":"home-premium"}))
        self.assertIn("Home",r)
        self.assertIn("light.a",r)
        self.assertNotIn("private",r)
