"""Uses a disposable DB and replaces the mail transport before app startup."""

import os, tempfile, unittest, re, secrets
from unittest.mock import patch
from fastapi.testclient import TestClient


class Portal(unittest.TestCase):
    def test_portal(self):
        import app, delivery

        if os.getenv("B2B_TEMP_POSTGRES") == "1":
            import pgserver

            pgdir = tempfile.TemporaryDirectory()
            pg = pgserver.get_server(pgdir.name)
            url = pg.get_uri()
        else:
            url = ""
        with tempfile.TemporaryDirectory() as d, patch.dict(
            os.environ,
            {
                "SQLITE_PATH": d + "/db",
                "RESEND_API_KEY": "test",
                "B2B_MAIL_FROM": "test@example.com",
            },
        ), patch.object(app, "DATABASE_URL", url), patch.object(
            delivery, "send"
        ) as mail, patch.object(
            delivery, "drain", wraps=delivery.drain
        ) as worker:
            # Drive delivery deterministically after startup.
            drain = worker._mock_wraps
            worker.side_effect = lambda *a: None
            with TestClient(app.app, base_url="https://testserver") as c:

                def post(path, **values):
                    html = c.get("/b2b/" + path).text
                    token = re.search('name="csrf_token" value="([^"]+)"', html)[1]
                    return c.post(
                        "/b2b/" + path,
                        data=dict(csrf_token=token, **values),
                        follow_redirects=False,
                    )

                def sent():
                    drain(app.db, app.SESSION_SECRET)
                    return mail.call_args.args[3]

                def action():
                    return sent().split("#token=")[1].split()[0]

                for lang in ("tr", "en", "fa", "ar"):
                    for path in (
                        "register",
                        "login",
                        "forgot",
                        "reset",
                        "verify",
                        "rfq",
                        "track",
                    ):
                        html = c.get("/b2b/" + path + "?lang=" + lang).text
                        direction = "rtl" if lang in ("fa", "ar") else "ltr"
                        self.assertIn(f'lang="{lang}" dir="{direction}"', html)
                data = dict(email="portal@example.com", password="portal-tests-123")
                self.assertEqual(
                    post("register", company="Portal", **data).status_code, 200
                )
                self.assertEqual(post("login", **data).status_code, 403)
                token = action()
                self.assertEqual(
                    post("verify", token=token, password=data["password"]).status_code,
                    200,
                )
                self.assertEqual(
                    post("verify", token=token, password=data["password"]).status_code,
                    400,
                )
                self.assertEqual(post("login", **data).status_code, 303)
                self.assertEqual(
                    post(
                        "rfq",
                        email="wrong@example.com",
                        company="Portal",
                        terms="CIF",
                        destination="Van",
                        products="TEST",
                    ).status_code,
                    200,
                )
                self.assertIn("/account?", sent())
                self.assertEqual(mail.call_args.args[1], data["email"])
                old = c.cookies.get("session")
                with app.db() as conn:
                    key = conn.execute("SELECT token_hash FROM b2b_rfq").fetchone()[0]
                    delivery.notify(conn, key, "shipped", "TGG-TEST")
                    for i in range(44):
                        code = secrets.token_hex(32)
                        conn.execute(
                            "INSERT INTO b2b_rfq(token_hash,company,email,products,destination,terms) VALUES (%s,'Test',%s,%s,'Van','FCA')",
                            (code, data["email"], str(i)),
                        )
                        conn.execute(
                            "INSERT INTO b2b_customer_requests VALUES (%s,%s)",
                            (code, data["email"]),
                        )
                self.assertIn("TGG-TEST", sent())
                for i, n in enumerate([20, 20, 5], 1):
                    self.assertEqual(
                        c.get("/b2b/account?p=" + str(i)).text.count("<article>"), n
                    )
                self.assertEqual(c.get("/b2b/account?p=0").status_code, 422)
                self.assertEqual(post("forgot", email=data["email"]).status_code, 200)
                token = action()
                self.assertEqual(
                    post("reset", token=token, password="replacement-123").status_code,
                    200,
                )
                self.assertEqual(
                    post("reset", token=token, password="another-pass-123").status_code,
                    400,
                )
                c.cookies.clear()
                c.cookies.set("session", old, domain="testserver.local", path="/")
                self.assertEqual(
                    c.get("/b2b/account", follow_redirects=False).status_code, 303
                )
                c.cookies.clear()
                self.assertEqual(post("login", **data).status_code, 401)
                data["password"] = "replacement-123"
                self.assertEqual(post("login", **data).status_code, 303)
                post("forgot", email=data["email"])
                token = action()
                with app.db() as conn:
                    conn.execute("UPDATE b2b_mail SET expires=0")
                self.assertEqual(
                    post("reset", token=token, password="expired-pass-123").status_code,
                    400,
                )
                for _ in range(8):
                    response = post("forgot", email="nobody@example.com")
                self.assertEqual(response.status_code, 429)
