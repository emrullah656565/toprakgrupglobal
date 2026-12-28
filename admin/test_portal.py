"""Uses a disposable DB and replaces the mail transport before app startup."""

import os, tempfile, unittest, re, secrets
from unittest.mock import patch
from fastapi.testclient import TestClient


class Portal(unittest.TestCase):
    def test_gmail_message(self):
        import delivery, json
        from base64 import urlsafe_b64decode
        from email import message_from_bytes, policy

        with patch.dict(
            os.environ, dict.fromkeys(delivery.GMAIL_KEYS, "fake")
        ), patch.object(
            delivery,
            "_post",
            side_effect=[{"access_token": "test-token"}, {"id": "test"}],
        ) as transport:
            delivery.send(
                "case01", "buyer@example.invalid", "Teklif alındı", "Sipariş alındı"
            )
            self.assertEqual(transport.call_count, 2)
            host, path, payload, headers = transport.call_args.args
            self.assertEqual(
                (host, path),
                (
                    "gmail.googleapis.com",
                    "/gmail/v1/users/toprake363@gmail.com/messages/send",
                ),
            )
            msg = message_from_bytes(
                urlsafe_b64decode(json.loads(payload)["raw"]), policy=policy.default
            )
            self.assertEqual(msg["From"].addresses[0].addr_spec, "toprake363@gmail.com")
            self.assertEqual(msg["Reply-To"], "toprake363@gmail.com")
            self.assertEqual(msg["To"], "buyer@example.invalid")
            self.assertIsNone(msg["Cc"])
            self.assertIsNone(msg["Bcc"])
            self.assertEqual(msg["Subject"], "Teklif alındı")
            self.assertEqual(msg.get_content().strip(), "Sipariş alındı")

    def test_brevo_request_and_failure(self):
        import delivery, json
        from unittest.mock import Mock

        response = Mock(status=201)
        response.read.return_value = b'{"messageId":"test-fixture-only"}'
        connection = Mock()
        connection.getresponse.return_value = response
        with patch.dict(os.environ, {"BREVO_API_KEY":"fixture-key", "BREVO_SENDER_EMAIL":"sender@example.invalid"}), patch.object(delivery.http.client, "HTTPSConnection", return_value=connection):
            delivery.send("fixture", "buyer@example.invalid", "Teklif bildirimi", "Test mesajı")
            args, kwargs = connection.request.call_args
            self.assertEqual(args, ("POST", "/v3/smtp/email"))
            payload = json.loads(kwargs["body"])
            self.assertEqual(payload["sender"]["email"], "sender@example.invalid")
            self.assertEqual(payload["to"], [{"email":"buyer@example.invalid"}])
            self.assertEqual(payload["replyTo"], {"email":delivery.MAILBOX})
            self.assertEqual(payload["subject"], "Teklif bildirimi")
            response.status = 503
            with self.assertRaises(RuntimeError):
                delivery.send("fixture", "buyer@example.invalid", "Teklif bildirimi", "Test mesajı")
            self.assertEqual(connection.close.call_count, 2)

    def test_contact_migration(self):
        import app, delivery

        with tempfile.TemporaryDirectory() as d, patch.dict(
            os.environ, {"SQLITE_PATH": d + "/data"}
        ), patch.object(app, "DATABASE_URL", ""):
            with app.db() as conn:
                conn.execute(
                    "CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT, updated_at TIMESTAMP)"
                )
                conn.execute(
                    "INSERT INTO settings(key,value) VALUES ('email','info@toprakgrupglobal.com.tr')"
                )
            app.init_db()
            self.assertEqual(app.public_content()["company"]["email"], delivery.MAILBOX)
            with app.db() as conn:
                conn.execute(
                    "UPDATE settings SET value='new@example.invalid' WHERE key='email'"
                )
            app.init_db()
            self.assertEqual(
                app.public_content()["company"]["email"], "new@example.invalid"
            )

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
                "GMAIL_CLIENT_ID": "test",
                "GMAIL_CLIENT_SECRET": "test",
                "GMAIL_REFRESH_TOKEN": "test",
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

                from portal_i18n import TEXT
                from jinja2 import Environment, FileSystemLoader
                template = Environment(loader=FileSystemLoader("templates"), autoescape=True).get_template("portal.html")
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
                        if path == "rfq":
                            self.assertIn(TEXT["rfq_review"][lang], html)
                            self.assertIn(TEXT["rfq_example"][lang], html)
                    receipt = template.render(title="received", lang=lang, customer=None,
                        t={key: value[lang] for key, value in TEXT.items()}, token="TEST-tracking-code")
                    self.assertIn(TEXT["rfq_saved"][lang], receipt)
                    self.assertIn(TEXT["rfq_next"][lang], receipt)
                    self.assertIn(TEXT["code"][lang], receipt)
                    self.assertIn("TEST-tracking-code", receipt)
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
                self.assertEqual(mail.call_count, 1)
                mail.reset_mock()
                sent()
                messages = {call.args[1]: call.args[3] for call in mail.call_args_list}
                self.assertIn("/account?", messages[data["email"]])
                self.assertIn("/admin/b2b", messages[delivery.MAILBOX])
                self.assertNotIn("token=", messages[delivery.MAILBOX])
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
                mail.reset_mock()
                sent()
                messages = {call.args[1]: call.args[3] for call in mail.call_args_list}
                self.assertIn("TGG-TEST", messages[data["email"]])
                self.assertIn("/admin/b2b/orders", messages[delivery.MAILBOX])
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

