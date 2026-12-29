"""Pruebas HTTP contra una biblioteca temporal, sin tocar datos reales."""

import base64
import json
import secrets
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import Handler
from core import Store


class API(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.server.long_tasks = 0
        cls.server.long_task_lock = threading.Lock()
        cls.server.store = Store(Path(cls.tmp.name) / "Biblioteca")
        cls.server.workspace = Path(cls.tmp.name).resolve()
        cls.server.token = secrets.token_urlsafe(32)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.tmp.cleanup()

    def request(self, path, data=None, headers=None):
        hdr = {
            "X-Bitacora-Token": self.server.token,
            "Content-Type": "application/json",
        }
        if headers:
            hdr.update(headers)
        req = Request(
            self.base + "/api/" + path,
            data=None if data is None else json.dumps(data).encode(),
            headers=hdr,
        )
        try:
            with urlopen(req) as r:
                return r.status, json.loads(r.read())
        except HTTPError as e:
            return e.code, json.loads(e.read())

    def test_laboratory_program_routes_open_standalone_and_linked_xps(self):
        from unittest.mock import patch

        with patch("file_actions.open_path") as opening:
            status, out = self.request("laboratory-program", dict(kind="XPS"))
            self.assertEqual(status, 200)
            self.assertEqual(out["mode"], "standalone")
            self.assertTrue(Path(out["path"]).is_file())
            _, d = self.request(
                "experiment", dict(name="XPS interactivo HTTP", date="2026-07-23")
            )
            _, d = self.request(
                "event",
                dict(
                    experiment=d["id"],
                    kind="XPS",
                    date="2026-08-28",
                    sample=d["samples"][0]["id"],
                ),
            )
            payload = dict(kind="XPS", experiment=d["id"], event=d["events"][-1]["id"])
            status, out = self.request("laboratory-program", payload)
            self.assertEqual(status, 200)
            self.assertEqual(out["mode"], "linked")
            self.assertEqual(
                self.request("laboratory-program", payload)[1]["notebook"]["id"],
                out["notebook"]["id"],
            )
            self.assertEqual(len(self.server.store.get(d["id"])["events"]), 1)
            self.assertGreaterEqual(opening.call_count, 3)
        self.assertEqual(
            self.request("laboratory-program", dict(kind="../XPS"))[0], 400
        )

    def test_journals_are_isolated_and_reveal_uses_registered_file(self):
        from unittest.mock import patch

        _, journal = self.request(
            "journal",
            dict(
                name="Bitácora HTTP",
                palette=["#112233", "#445566", "#778899"],
                background="#fafafa",
                card_style="recto",
            ),
        )
        try:
            self.assertEqual(
                self.request("journal", dict(action="activate", id=journal["id"]))[0],
                200,
            )
            _, d = self.request(
                "experiment", dict(name="HTTP aislado", date="2026-11-04")
            )
            _, d = self.request(
                "event",
                dict(
                    experiment=d["id"],
                    kind="UV-Vis",
                    date="2026-11-04",
                    sample=d["samples"][0]["id"],
                ),
            )
            _, f = self.request(
                "upload",
                dict(
                    experiment=d["id"],
                    event=d["events"][-1]["id"],
                    name="data.csv",
                    content=base64.b64encode(b"x,A\n1,2\n2,3").decode(),
                ),
            )
            _, info = self.request("state")
            self.assertEqual(info["journals"]["members"][d["id"]], journal["id"])
            status, out = self.request(
                "map", dict(selected=d["id"], scope="branch", journal_id=journal["id"])
            )
            self.assertEqual(status, 200)
            self.assertEqual(out["model"]["record_count"], 1)
            self.assertNotIn("biblioteca", {n["id"] for n in out["model"]["nodes"]})
            self.assertEqual(
                self.request(
                    "map",
                    dict(
                        selected=d["id"], scope="branch", journal_id="mi-bitacora-2026"
                    ),
                )[0],
                400,
            )
            with patch("file_actions.reveal") as reveal:
                status, _ = self.request(
                    "open", dict(id=d["id"], file=f["id"], which="reveal")
                )
                self.assertEqual(status, 200)
                self.assertEqual(
                    reveal.call_args.args[0],
                    self.server.store.filepath(d["id"], f["id"]),
                )
            with patch("file_actions.open_path") as opener:
                self.assertEqual(
                    self.request("open", dict(id=d["id"], which="notebook"))[0], 200
                )
                self.assertEqual(opener.call_args.args[0].suffix, ".nb")
            self.assertEqual(
                self.request("journal", dict(action="activate", id="missing"))[0], 400
            )
            self.assertEqual(
                self.request(
                    "journal",
                    dict(name="Unauthorized"),
                    headers={"X-Bitacora-Token": ""},
                )[0],
                400,
            )
        finally:
            self.request("journal", dict(action="activate", id="mi-bitacora-2026"))

    def test_methods_private_api_and_long_task_cleanup(self):
        self.assertEqual(
            self.request("methods", headers={"X-Bitacora-Token": ""})[0], 400
        )
        status, catalog = self.request("methods")
        self.assertEqual(status, 200)
        self.assertTrue(any(m["id"] == "xps" for m in catalog["methods"]))
        _, d = self.request("experiment", dict(name="API métodos", date="2026-11-05"))
        _, d = self.request(
            "event",
            dict(
                experiment=d["id"],
                kind="UV-Vis",
                date="2026-11-05",
                sample=d["samples"][0]["id"],
            ),
        )
        eid = d["events"][-1]["id"]
        _, f = self.request(
            "upload",
            dict(
                experiment=d["id"],
                event=eid,
                name="uv.csv",
                content=base64.b64encode(b"x,A\n400,1\n410,2\n420,3").decode(),
            ),
        )
        status, result = self.request(
            "method-run",
            dict(
                experiment=d["id"],
                event=eid,
                kind="uv",
                files=[f["id"]],
                options=dict(evaluate_wolfram=False),
            ),
        )
        self.assertEqual(status, 200)
        self.assertEqual(self.server.long_tasks, 0)
        self.assertTrue(any(f["role"] == "notebook" for f in result["files"]))
        self.assertEqual(
            self.request(
                "method-run",
                dict(
                    experiment=d["id"],
                    event=eid,
                    kind="bad",
                    files=[f["id"]],
                    options={},
                ),
            )[0],
            400,
        )
        self.assertEqual(self.server.long_tasks, 0)

    def test_report_api_requires_auth_and_records(self):
        self.assertEqual(
            self.request("reports", headers={"X-Bitacora-Token": ""})[0], 400
        )
        self.assertEqual(
            self.request("report", dict(records=[], events=[], figures=[]))[0], 400
        )
        self.assertEqual(self.server.long_tasks, 0)
        self.assertEqual(self.request("report-file?id=missing&which=pdf")[0], 400)
        self.assertEqual(
            self.request("reference", dict(id="https://untrusted.invalid"))[0], 400
        )

    def test_pending_organization_and_collection_api(self):
        from unittest.mock import patch

        _, d = self.request(
            "experiment", dict(name="Pendientes API", date="2026-11-01")
        )
        _, d = self.request(
            "event",
            dict(
                experiment=d["id"],
                kind="UV-Vis",
                date="2026-11-02",
                sample=d["samples"][0]["id"],
            ),
        )
        e = d["events"][-1]["id"]
        _, items = self.request("pending")
        self.assertTrue(
            any(i.get("event_id") == e and i["action"] == "attach" for i in items)
        )
        _, config = self.request("organization?id=" + d["id"])
        config["sample_rules"][d["samples"][0]["id"]] = dict(label="Madre API")
        code, _ = self.request("organization", dict(config, id=d["id"]))
        self.assertEqual(code, 200)
        self.assertEqual(self.request("organization", dict(config, id=d["id"]))[0], 400)
        self.assertEqual(
            self.request("pending", headers={"X-Bitacora-Token": ""})[0], 400
        )
        _, f = self.request(
            "upload",
            dict(
                experiment=d["id"],
                event=e,
                name="data.csv",
                content=base64.b64encode(b"x,A\n400,1\n410,3\n420,2").decode(),
            ),
        )
        with patch("collection_notebooks.shutil.which", return_value=None):
            code, result = self.request(
                "collection-notebook", dict(experiment=d["id"], events=[e])
            )
        self.assertEqual(code, 200)
        self.assertEqual(result["notebook"]["name"], "Conjunto.nb")
        self.assertEqual(self.server.long_tasks, 0)

    def test_unauthorized_requests(self):
        self.assertEqual(
            self.request("state", headers={"X-Bitacora-Token": ""})[0], 400
        )
        self.assertEqual(
            self.request("state", headers={"Origin": "https://foreign.invalid"})[0], 400
        )
        self.assertEqual(
            self.request("state", headers={"Host": "foreign.invalid"})[0], 400
        )

    def test_cs_oleate_relationship_api(self):
        status, stock = self.request(
            "experiment", {"date": "2026-10-01", "synthesis_type": "cs_oleato"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(stock["batch_volume_ml"], 20)
        status, d = self.request(
            "experiment",
            {
                "date": "2026-10-02",
                "cs_oleate_batch_id": stock["id"],
                "parameters": {"volumen_Cs_mL": 0.5},
            },
        )
        self.assertEqual(status, 200)
        status, state = self.request("state")
        self.assertEqual(status, 200)
        lot = next(x for x in state["experiments"] if x["id"] == stock["id"])
        self.assertEqual(lot["cs_oleate"]["uses"][0]["id"], d["id"])
        self.assertEqual(lot["cs_oleate"]["balance_ml"], 19.5)
        status, result = self.request(
            "experiment", {"id": d["id"], "parameters": {"volumen_Cs_mL": 21}}
        )
        self.assertEqual(status, 400)
        self.assertIn("volumen", result["error"])

    def test_reagents_configuration_and_archify_api(self):
        status, d = self.request(
            "experiment",
            {
                "date": "2026-10-28",
                "name": "API reactivos",
                "reagents": [{"name": "SnBr3", "quantity": 2, "unit": "mmol"}],
            },
        )
        self.assertEqual(status, 200)
        _, state = self.request("state")
        self.assertIn("SnBr3", state["configuration"]["reagents"])
        cfg = state["configuration"]
        cfg["plot_styles"]["pl"]["title"] = "PL desde API"
        self.assertEqual(self.request("configuration", cfg)[0], 200)
        self.assertEqual(self.request("configuration", cfg)[0], 400)
        status, out = self.request("map", {"selected": d["id"], "mode": "tree"})
        self.assertEqual(status, 200)
        self.assertEqual(out["model"]["record_count"], 1)
        self.assertIn("<svg", out["html"])

    def test_map_record_scope_and_local_ui_modules(self):
        _, seed = self.request("experiment", {"date": "2026-11-01", "name": "API seed"})
        _, child = self.request(
            "experiment",
            {
                "date": "2026-11-02",
                "name": "API child",
                "precursor_links": [{"record_id": seed["id"]}],
            },
        )
        code, out = self.request("map", {"selected": child["id"], "scope": "record"})
        self.assertEqual(code, 200)
        self.assertEqual(out["model"]["record_count"], 1)
        self.assertTrue(
            all(n["record_id"] == child["id"] for n in out["model"]["nodes"])
        )
        self.assertEqual(self.request("map", {"scope": "record"})[0], 400)
        for module in (
            "app",
            "shell",
            "forms",
            "materials",
            "records",
            "characterizations",
            "analysis",
            "configuration",
            "map",
            "help",
            "pending",
            "organize",
            "reporting",
        ):
            with urlopen(self.base + "/" + module + ".js") as response:
                self.assertEqual(response.status, 200)
                self.assertIn("javascript", response.headers["Content-Type"])
        try:
            urlopen(self.base + "/workspace.js")
        except HTTPError as e:
            self.assertEqual(e.code, 404)
        else:
            self.fail("El módulo retirado sigue publicado.")

    def test_canvas_registration_templates_and_custom_catalog(self):
        payload = dict(
            request_id="API-canvas-request-0001",
            activity="otro",
            custom_kind="Secado API",
            mode="new",
            fields=dict(
                name="API recibida",
                date="2026-11-04",
                compound="Material",
                kind="Secado API",
            ),
            origin=dict(
                mode="as_received",
                note="Material comercial de prueba",
                supplier="Proveedor QA",
            ),
        )
        status, r = self.request("register", payload)
        self.assertEqual(status, 200)
        status, repeated = self.request("register", payload)
        self.assertEqual(status, 200)
        self.assertEqual(r["record_id"], repeated["record_id"])
        self.assertTrue(repeated["repeated"])
        status, state = self.request("state")
        self.assertEqual(status, 200)
        self.assertTrue(
            any(a["id"] == "custom:Secado API" for a in state["activity_types"])
        )
        self.assertTrue(
            any(
                t["id"] == r["template_id"]
                and t["activity_type"] == "custom:Secado API"
                for t in state["templates"]
            )
        )
        status, layout = self.request("canvas-layout?key=board")
        self.assertEqual(status, 200)
        status, saved = self.request(
            "canvas-layout",
            dict(
                layout,
                key="board",
                positions={"r_" + r["record_id"]: {"x": 10, "y": 20}},
                camera={"x": 30, "y": 40, "scale": 0.8},
            ),
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            self.request("canvas-layout", dict(layout, key="board"))[0], 400
        )
        self.assertEqual(
            self.request("register", payload, headers={"X-Bitacora-Token": ""})[0], 400
        )

    def test_map_and_configuration_require_session(self):
        for route in ("map", "configuration"):
            self.assertEqual(
                self.request(route, {}, headers={"X-Bitacora-Token": ""})[0], 400
            )

    def test_full_workflow_and_saved_analysis(self):
        status, d = self.request(
            "experiment", {"date": "2026-10-16", "main_parameter": "5s"}
        )
        self.assertEqual(status, 200)
        status, d = self.request(
            "event",
            {
                "experiment": d["id"],
                "kind": "PLQY",
                "date": "2026-10-16",
                "sample": d["samples"][0]["id"],
            },
        )
        self.assertEqual(status, 200)
        event = d["events"][-1]["id"]
        status, f = self.request(
            "upload",
            {
                "experiment": d["id"],
                "event": event,
                "name": "PL.SSM",
                "content": base64.b64encode(b"header\n400 1\n401 2\n402 3\n").decode(),
            },
        )
        self.assertEqual(status, 200)
        status, s = self.request("spectrum?experiment=" + d["id"] + "&file=" + f["id"])
        self.assertEqual(status, 200)
        self.assertEqual(s[0]["points"][1], [401, 2])
        payload = {
            "experiment": d["id"],
            "event": event,
            "save": True,
            "confirmed": True,
            "source": "Referencia ficticia para prueba",
            "conditions": "Datos sintéticos; configuración comparable",
            "excitation": "400",
            "phi": 0.49,
            "nx": 1.375,
            "ns": 1.36,
            "sample": [{"a": a, "area": a * 200} for a in [0.01, 0.02, 0.03]],
            "reference": [{"a": a, "area": a * 400} for a in [0.01, 0.02, 0.03]],
        }
        status, r = self.request("qy", payload)
        self.assertEqual(status, 200)
        self.assertAlmostEqual(r["phi"], 0.49 * 0.5 * (1.375 / 1.36) ** 2)
        self.assertEqual(len(r["trace"]), 6)
        result = self.server.store.get(d["id"])["events"][-1]["analyses"][-1]
        self.assertEqual(result["input"]["source"], payload["source"])

    def test_attachment_batch_is_atomic_and_preview_is_private(self):
        _, d = self.request("experiment", dict(name="Batch QA", date="2026-11-04"))
        _, d = self.request(
            "event",
            dict(
                experiment=d["id"],
                kind="Raman",
                date="2026-11-04",
                sample=d["samples"][0]["id"],
            ),
        )
        event = d["events"][-1]["id"]
        payload = dict(
            experiment=d["id"],
            event=event,
            files=[
                dict(
                    name="one.csv",
                    content=base64.b64encode(b"x,A\n1,1\n2,2\n3,3").decode(),
                ),
                dict(name="two.txt", content="not-base64"),
            ],
        )
        self.assertEqual(self.request("upload-batch", payload)[0], 400)
        self.assertEqual(self.server.store.get(d["id"])["files"], [])
        payload["files"] = payload["files"][:1]
        status, files = self.request("upload-batch", payload)
        self.assertEqual(status, 200)
        from unittest.mock import patch

        with patch("notebooks.shutil.which", return_value=None):
            status, bundle = self.request(
                "notebook",
                dict(experiment=d["id"], event=event, files=[files[0]["id"]]),
            )
        self.assertEqual(status, 200)
        self.assertEqual(self.server.long_tasks, 0)
        preview = next(f for f in bundle["files"] if f["role"] == "preview")
        self.assertEqual(
            self.request(
                "preview?experiment=" + d["id"] + "&file=" + preview["id"],
                headers={"X-Bitacora-Token": ""},
            )[0],
            400,
        )
        with urlopen(
            Request(
                self.base
                + "/api/preview?experiment="
                + d["id"]
                + "&file="
                + preview["id"],
                headers={"X-Bitacora-Token": self.server.token},
            )
        ) as response:
            self.assertEqual(response.headers["Content-Type"], "image/svg+xml")
            self.assertIn(b"<svg", response.read())

    def test_import_outside_workspace_rejected(self):
        status, r = self.request(
            "import", {"experiment": "none", "event": "none", "paths": ["/etc/passwd"]}
        )
        self.assertEqual(status, 400)
        self.assertIn("dentro de Experimentos", r["error"])

    def test_spectral_plqy_keeps_provenance(self):
        _, d = self.request(
            "experiment", {"date": "2026-10-16", "main_parameter": "trace"}
        )
        _, d = self.request(
            "event",
            {
                "experiment": d["id"],
                "kind": "PLQY",
                "date": "2026-10-16",
                "sample": d["samples"][0]["id"],
            },
        )
        event = d["events"][-1]["id"]
        _, f = self.request(
            "upload",
            {
                "experiment": d["id"],
                "event": event,
                "name": "uv.csv",
                "content": base64.b64encode(b"399,0.02\n400,0.02\n401,0.02").decode(),
            },
        )
        payload = {
            "experiment": d["id"],
            "event": event,
            "save": False,
            "confirmed": True,
            "source": "Prueba",
            "conditions": "Prueba",
            "excitation": 400,
            "phi": 0.49,
            "nx": 1,
            "ns": 1,
            "sample": [
                {
                    "a": 0.02,
                    "area": 4,
                    "uv_source": {
                        "experiment": d["id"],
                        "file": f["id"],
                        "column": 1,
                        "excitation": 400,
                    },
                },
                {"a": 0.03, "area": 6},
                {"a": 0.04, "area": 8},
            ],
            "reference": [
                {"a": 0.02, "area": 8},
                {"a": 0.03, "area": 12},
                {"a": 0.04, "area": 16},
            ],
        }
        status, r = self.request("qy", payload)
        self.assertEqual(status, 200)
        self.assertEqual(r["trace"][0]["uv_source"]["sha256"], f["sha256"])
        payload["excitation"] = 401
        self.assertEqual(self.request("qy", payload)[0], 400)

    def test_integrate_actual_file(self):
        _, d = self.request(
            "experiment", {"date": "2026-10-16", "main_parameter": "area"}
        )
        _, d = self.request(
            "event",
            {
                "experiment": d["id"],
                "kind": "PL coloide",
                "date": "2026-10-16",
                "sample": d["samples"][0]["id"],
            },
        )
        event = d["events"][-1]["id"]
        _, f = self.request(
            "upload",
            {
                "experiment": d["id"],
                "event": event,
                "name": "test.csv",
                "content": base64.b64encode(b"400,0\n401,1\n403,3").decode(),
            },
        )
        status, r = self.request(
            "integrate",
            {
                "experiment": d["id"],
                "file": f["id"],
                "column": 1,
                "lo": 400.5,
                "hi": 402.5,
                "excitation": 401,
            },
        )
        self.assertEqual(status, 200)
        self.assertAlmostEqual(r["area"], 3)
        self.assertEqual(r["absorbance"], 1)


if __name__ == "__main__":
    unittest.main()
