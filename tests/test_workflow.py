"""Integración con MySQL real en una base aleatoria, aislada y eliminada al terminar.

Ejecutar: python -m unittest discover -s tests -v
Usa DB_HOST/DB_PORT/DB_USER/DB_PASS. Nunca usa la base de producción.
"""
import os
import io
import secrets
import tempfile
import unittest
from unittest.mock import patch
import pymysql


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database = "centinela_test_" + secrets.token_hex(6)
        cls.env = patch.dict(os.environ, {"DB_NAME": cls.database, "DATABASE_URL": "", "ADMIN_EMAIL": "", "ADMIN_PASSWORD": ""})
        cls.env.start()
        from app import create_app
        from manage import initialize
        cls.uploads = tempfile.TemporaryDirectory(prefix="centinela-test-")
        cls.app = create_app({"TESTING": True, "SECRET_KEY": "isolated-test-key", "SESSION_COOKIE_SECURE": False, "UPLOAD_DIR": cls.uploads.name})
        with cls.app.app_context():
            initialize()

    @classmethod
    def tearDownClass(cls):
        # El nombre nace en esta prueba; no acepta un nombre suministrado por entorno.
        assert cls.database.startswith("centinela_test_") and len(cls.database) == 27
        connection = pymysql.connect(host=os.getenv("DB_HOST", "127.0.0.1"), port=int(os.getenv("DB_PORT", "3306")),
                                     user=os.getenv("DB_USER", "root"), password=os.getenv("DB_PASS", ""), autocommit=True)
        with connection.cursor() as cursor:
            cursor.execute("DROP DATABASE `" + cls.database + "`")
        connection.close()
        cls.uploads.cleanup()
        cls.env.stop()

    def client(self):
        client = self.app.test_client()
        client.csrf = client.get("/api/auth").json["csrf"]
        return client

    def send(self, client, path, payload, method="POST", status=200, **kwargs):
        result = client.open("/api" + path, method=method, json=payload,
                             headers={"X-CSRF-Token": client.csrf}, **kwargs)
        self.assertEqual(result.status_code, status, result.json)
        return result.json

    def staff(self, role="admin", institution=None):
        from server.database import query
        from server.passwords import hash_password
        email = secrets.token_hex(6) + "@example.test"
        with self.app.app_context():
            uid = query("INSERT INTO usuarios(name,email,password_hash,role,specialist_type,institution_id) VALUES(?,?,?,?,?,?)",
                        ["Prueba", email, hash_password("Clave-de-prueba-123"), role, "institucion" if institution else "profesional", institution], write=True)
        client = self.client()
        self.send(client, "/auth", {"email": email, "password": "Clave-de-prueba-123"})
        return client, uid, email

    def report(self, client=None, **extra):
        client = client or self.client()
        payload = {"type": "Digital", "date": "2026-01-01", "zone": "Municipio de prueba",
                   "description": "Descripción suficiente de un incidente de prueba.", "consent": True}
        payload.update(extra)
        return self.send(client, "/reports", payload, status=201)

    def test_admin_multi_device_and_citizen_boundary(self):
        first, uid, email = self.staff()
        second = self.client()
        user = self.send(second, "/auth", {"email": email.upper(), "password": "Clave-de-prueba-123"}, environ_overrides={"REMOTE_ADDR": "203.0.113.50"})
        self.assertEqual(user["user"]["role"], "admin")
        self.assertEqual(first.get("/api/admin/users").status_code, 200)
        self.assertEqual(second.get("/api/admin/users").status_code, 200)
        self.send(second, "/auth", {}, method="DELETE")
        self.assertEqual(first.get("/api/admin/users").status_code, 200)
        citizen, _, _ = self.staff("ciudadano")
        self.assertEqual(citizen.get("/api/admin/users").status_code, 403)
        self.assertEqual(citizen.get("/api/admin/routing-rules").status_code, 403)
        self.send(citizen, "/admin/routing-rules", {}, status=403)
        self.assertEqual(self.client().post("/api/auth", json={}).status_code, 403)

    def test_assessment_privacy_coordinates_and_legacy(self):
        client, uid, _ = self.staff("ciudadano")
        r = self.report(client, assessment={"threats": True}, latitude=19.4, longitude=-98.9, contact="No guardar")
        detail = self.send(client, "/track", {"id": r["id"], "token": r["token"]})["report"]
        self.assertEqual(r["risk"], "Alta")
        self.assertIsNone(detail["contact"])
        self.assertEqual(detail["assessment"]["latitude"], 19.4)
        self.send(self.client(), "/track", {"id": r["id"], "token": "incorrecta"}, status=404)
        self.assertEqual(self.report()["status"], "Nuevo")
        self.assertEqual(self.report(urgent=True)["risk"], "Urgente")
        self.assertEqual(self.report(type="Sexual")["risk"], "Alta")
        for bad in ({"latitude": 91, "longitude": 0}, {"latitude": 10}, {"assessment": {"threats": "false"}}):
            with self.subTest(bad=bad):
                payload = {"type": "Digital", "date": "2026-01-01", "zone": "Prueba", "description": "Descripción con veinte caracteres", "consent": True, **bad}
                self.send(self.client(), "/reports", payload, status=422)

    def test_routing_assignment_notifications_and_deactivation(self):
        from server.database import query
        admin, _, _ = self.staff()
        institution = admin.get("/api/directory").json["items"][0]["id"]
        worker, worker_id, _ = self.staff("especialista", institution)
        other, _, _ = self.staff("especialista")
        zone = secrets.token_hex(8)
        rule = self.send(admin, "/admin/routing-rules", {"name": "Atención digital", "case_type": "Digital", "risk": "Alta", "zone": zone, "institution_id": institution, "priority": 1}, status=201)
        r = self.report(zone=zone, assessment={"threats": True})
        self.assertEqual(r["status"], "Canalizado")
        detail = worker.get("/api/admin/reports/" + r["id"]).json["report"]
        self.assertEqual(detail["specialist_id"], worker_id)
        self.assertEqual(len(detail["referrals"]), 1)
        self.assertEqual(other.get("/api/admin/reports/" + r["id"]).status_code, 404)
        notices = worker.get("/api/notifications").json["items"]
        self.assertTrue(any(n["report_id"] == r["id"] for n in notices))
        self.send(worker, f'/admin/reports/{r["id"]}/accept', {})
        self.send(admin, "/admin/routing-rules/" + rule["id"], {"active": False}, method="PATCH")
        self.assertEqual(self.report(zone=zone, assessment={"threats": True})["status"], "Nuevo")

    def test_closure_reopen_feedback_notes_and_tasks(self):
        admin, _, _ = self.staff()
        visitor = self.client()
        r = self.report(visitor)
        path = "/admin/reports/" + r["id"]
        self.send(admin, path + "/notes", {"detail": "Mensaje interno de prueba"}, status=201)
        self.send(admin, path + "/tasks", {"detail": "Seguimiento de prueba", "due_date": "2026-01-01"}, status=201)
        self.send(visitor, f'/reports/{r["id"]}/feedback', {"token": r["token"], "score": 5}, status=409)
        update = {"status": "Cerrado", "risk": "Media", "action": "Atención concluida", "lessons": "Lección confidencial de prueba"}
        self.send(admin, path, update, method="PATCH")
        detail = self.send(visitor, "/track", {"id": r["id"], "token": r["token"]})["report"]
        self.assertNotIn("notes", detail)
        self.assertNotIn("lessons", detail["closures"][0])
        self.assertEqual(admin.get("/api" + path).json["report"]["closures"][0]["lessons"], update["lessons"])
        self.send(visitor, f'/reports/{r["id"]}/feedback', {"token": r["token"], "score": 5, "comment": "Gracias"})
        self.send(admin, path, {**update, "status": "En proceso"}, method="PATCH")
        self.send(admin, path, update, method="PATCH")
        self.assertEqual(len(admin.get("/api" + path).json["report"]["closures"]), 2)
        self.assertGreaterEqual(admin.get("/api/admin/stats").json["closures"], 2)

    def test_bootstrap_and_repeated_migration_preserve_data(self):
        from manage import bootstrap_administrator, initialize
        from server.database import query
        from server.passwords import verify_password
        email = secrets.token_hex(6) + "@example.test"
        r = self.report()
        with self.app.app_context(), patch.dict(os.environ, {"ADMIN_EMAIL": email, "ADMIN_PASSWORD": "Clave-inicial-123"}):
            bootstrap_administrator()
            before = query("SELECT * FROM usuarios WHERE email=?", [email], one=True)
            with patch.dict(os.environ, {"ADMIN_PASSWORD": "Otra-clave-distinta"}):
                initialize()
            after = query("SELECT * FROM usuarios WHERE email=?", [email], one=True)
            with patch.dict(os.environ, {"ADMIN_PASSWORD": ""}):
                bootstrap_administrator()
            self.assertEqual(before["password_hash"], after["password_hash"])
            self.assertTrue(verify_password(after["password_hash"], "Clave-inicial-123"))
            self.assertIsNotNone(query("SELECT id FROM reportes WHERE id=?", [r["id"]], one=True))

    def test_evidence_and_drafts_keep_authorization(self):
        owner, _, _ = self.staff("ciudadano")
        other, _, _ = self.staff("ciudadano")
        admin, _, _ = self.staff()
        draft = {"type": "Digital", "assessment": {"threats": True}, "latitude": 19.4, "longitude": -98.9}
        self.send(owner, "/draft", draft, method="PUT")
        self.assertEqual(owner.get("/api/draft").json["draft"], draft)
        self.assertIsNone(other.get("/api/draft").json["draft"])
        r = self.report(owner, anonymous=False)
        for client, expected in ((owner, 201), (admin, 201), (other, 404)):
            response = client.post(f'/api/reports/{r["id"]}/files',
                                   data={"file": (io.BytesIO(b"%PDF-1.4\nprueba\n%%EOF"), "prueba.pdf")},
                                   headers={"X-CSRF-Token": client.csrf})
            self.assertEqual(response.status_code, expected, response.json)
        detail = admin.get("/api/admin/reports/" + r["id"]).json["report"]
        self.assertEqual(len(detail["files"]), 2)
        with admin.get("/api/files/" + str(detail["files"][0]["id"])) as response:
            self.assertEqual(response.status_code, 200)
        self.send(owner, "/draft", {}, method="DELETE")
        self.assertIsNone(owner.get("/api/draft").json["draft"])


if __name__ == "__main__":
    unittest.main()
