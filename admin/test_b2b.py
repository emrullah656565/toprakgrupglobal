import os, tempfile, re, unittest
from pathlib import Path
from fastapi.testclient import TestClient


class RFQTest(unittest.TestCase):
    def test_flow(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ["DATABASE_URL"] = ""
            for key in (
                "GMAIL_CLIENT_ID",
                "GMAIL_CLIENT_SECRET",
                "GMAIL_REFRESH_TOKEN",
                "RENDER",
            ):
                os.environ.pop(key, None)
            os.environ["SQLITE_PATH"] = str(Path(d) / "test.db")
            os.environ["ADMIN_INITIAL_PASSWORD"] = "test-only-password-123"
            os.environ["ADMIN_USERNAME"] = "testadmin"
            from app import app

            with TestClient(app, base_url="https://testserver") as c:

                def csrf(path):
                    return re.search(
                        r'name="csrf_token" value="([^"]+)"', c.get(path).text
                    ).group(1)

                self.assertEqual(c.get("/health").status_code, 200)
                mirror = "https://toprak-grup-global.onrender.com"
                api = "/api/public/content?kind=product"
                result = c.get(api, headers={"Origin": mirror})
                self.assertEqual(result.headers["Access-Control-Allow-Origin"], mirror)
                self.assertIn("Origin", result.headers["Vary"])
                foreign = c.get(api, headers={"Origin": "https://other.example"})
                self.assertNotEqual(
                    foreign.headers["Access-Control-Allow-Origin"],
                    "https://other.example",
                )
                ready = c.get("/api/public/ready", headers={"Origin": mirror})
                self.assertEqual(ready.json(), {"status": "ok"})
                self.assertEqual(ready.headers["Cache-Control"], "no-store")
                self.assertEqual(ready.headers["Access-Control-Allow-Origin"], mirror)
                denied_origin = c.get("/api/public/ready", headers={"Origin": "https://foreign.example"})
                self.assertNotEqual(denied_origin.headers["Access-Control-Allow-Origin"], "https://foreign.example")
                private = c.get("/b2b/rfq", headers={"Origin": mirror})
                self.assertNotIn("Access-Control-Allow-Origin", private.headers)
                prefill = c.get("/b2b/rfq", params={"products": "GPPS 24 ton <script>"})
                self.assertIn("GPPS 24 ton &lt;script&gt;", prefill.text)
                self.assertEqual(
                    c.get("/b2b/rfq", params={"products": "x" * 3001}).status_code, 400
                )
                denied = c.get("/admin/b2b", follow_redirects=False)
                self.assertEqual(denied.status_code, 303)
                self.assertEqual(denied.headers["location"], "/admin/login")
                data = dict(
                    company="Test company",
                    email="test@example.com",
                    products="GPPS 100 MT",
                    destination="Mersin",
                    terms="CIF",
                )
                self.assertEqual(
                    c.post("/b2b/rfq", data=dict(data, csrf_token="bad")).status_code,
                    403,
                )
                self.assertEqual(
                    c.post(
                        "/admin/login",
                        data=dict(
                            username="testadmin",
                            password="test-only-password-123",
                            csrf_token="bad",
                        ),
                    ).status_code,
                    403,
                )
                invalid = c.post(
                    "/b2b/register",
                    data=dict(
                        company="Test",
                        email="test@example.com",
                        password="shortPASS",
                        csrf_token=csrf("/b2b/register"),
                    ),
                )
                self.assertEqual(invalid.status_code, 422)
                self.assertNotIn("shortPASS", invalid.text)
                key = csrf("/b2b/rfq")
                self.assertEqual(
                    c.post(
                        "/b2b/rfq", data=dict(data, csrf_token=key, terms="INVALID")
                    ).status_code,
                    400,
                )
                response = c.post("/b2b/rfq", data=dict(data, csrf_token=key))
                self.assertEqual(response.status_code, 200)
                token = re.search(r'<code dir="ltr">([A-Za-z0-9_-]{43})</code>', response.text).group(1)
                self.assertIn(
                    "received",
                    c.post(
                        "/b2b/track",
                        data=dict(token=token, csrf_token=csrf("/b2b/track")),
                    ).text,
                )
                self.assertEqual(
                    c.post(
                        "/b2b/track", data=dict(token="wrong", csrf_token=key)
                    ).status_code,
                    404,
                )
                c.post(
                    "/admin/login",
                    data=dict(
                        username="testadmin",
                        password="test-only-password-123",
                        csrf_token=key,
                    ),
                )
                inbox = c.get("/admin/b2b?view=tests")
                self.assertEqual(inbox.status_code, 200)
                self.assertIn("Test company", inbox.text)
                import hashlib

                c.post(
                    "/admin/b2b",
                    data=dict(
                        key=hashlib.sha256(token.encode()).hexdigest(),
                        status="quoted",
                        csrf_token=csrf("/admin/b2b?view=tests"),
                    ),
                )
                self.assertIn(
                    "quoted",
                    c.post(
                        "/b2b/track",
                        data=dict(token=token, csrf_token=csrf("/b2b/track")),
                    ).text,
                )
                c.cookies.clear()
                self.assertEqual(
                    c.get("/b2b/account", follow_redirects=False).status_code, 303
                )
                for email in ("first@example.com", "second@example.com"):
                    self.assertEqual(
                        c.post(
                            "/b2b/register",
                            data=dict(
                                email=email,
                                company="Customer",
                                password="customer-test-123",
                                csrf_token=csrf("/b2b/register"),
                            ),
                            follow_redirects=False,
                        ).status_code,
                        303,
                    )
                self.assertEqual(
                    c.post(
                        "/b2b/login",
                        data=dict(
                            email="first@example.com",
                            password="wrong",
                            csrf_token=csrf("/b2b/login"),
                        ),
                    ).status_code,
                    401,
                )
                c.post(
                    "/b2b/login",
                    data=dict(
                        email="first@example.com",
                        password="customer-test-123",
                        csrf_token=csrf("/b2b/login"),
                    ),
                )
                c.post(
                    "/b2b/rfq",
                    data=dict(
                        data,
                        products="PRIVATE-FIRST-QUOTE",
                        csrf_token=csrf("/b2b/rfq"),
                    ),
                )
                self.assertIn("PRIVATE-FIRST-QUOTE", c.get("/b2b/account").text)
                denied = c.get("/admin/b2b", follow_redirects=False)
                self.assertEqual(denied.status_code, 303)
                self.assertEqual(denied.headers["location"], "/admin/login")
                c.post("/b2b/logout", data=dict(csrf_token=csrf("/b2b/account")))
                c.post(
                    "/b2b/login",
                    data=dict(
                        email="second@example.com",
                        password="customer-test-123",
                        csrf_token=csrf("/b2b/login"),
                    ),
                )
                self.assertNotIn("PRIVATE-FIRST-QUOTE", c.get("/b2b/account").text)
                denied_orders = c.get("/admin/b2b/orders", follow_redirects=False)
                self.assertEqual(denied_orders.status_code, 303)
                self.assertEqual(denied_orders.headers["location"], "/admin/login")
                self.assertNotIn("PRIVATE-FIRST-QUOTE", c.get("/b2b/orders").text)
                c.cookies.clear()
                c.post(
                    "/admin/login",
                    data=dict(
                        username="testadmin",
                        password="test-only-password-123",
                        csrf_token=csrf("/b2b/rfq"),
                    ),
                )
                inbox = c.get("/admin/b2b?view=tests").text
                key = re.search(
                    r'PRIVATE-FIRST-QUOTE.*?name="key" value="([a-f0-9]{64})"',
                    inbox,
                    re.S,
                ).group(1)
                c.post(
                    "/admin/b2b",
                    data=dict(key=key, status="quoted", csrf_token=csrf("/admin/b2b?view=tests")),
                )
                k = csrf("/admin/b2b/orders")
                self.assertEqual(
                    c.post(
                        "/admin/b2b/orders/create",
                        data=dict(key=key, csrf_token=k),
                        follow_redirects=False,
                    ).status_code,
                    303,
                )
                self.assertEqual(
                    c.post(
                        "/admin/b2b/orders/create", data=dict(key=key, csrf_token=k)
                    ).status_code,
                    409,
                )
                oid = re.search(
                    r"TGG-[A-F0-9]{20}", c.get("/admin/b2b/orders").text
                ).group()

                def change(status, **extra):
                    return c.post(
                        "/admin/b2b/orders/update",
                        data=dict(order_id=oid, status=status, csrf_token=k, **extra),
                        follow_redirects=False,
                    ).status_code

                self.assertEqual(
                    c.post(
                        "/admin/b2b/orders/update",
                        data=dict(order_id=oid, status="cancelled", csrf_token="bad"),
                    ).status_code,
                    403,
                )
                self.assertEqual(
                    c.post(
                        "/admin/b2b", data=dict(key=key, status="closed", csrf_token=k)
                    ).status_code,
                    409,
                )
                self.assertEqual(change("confirmed"), 303)
                self.assertEqual(change("delivered"), 409)
                self.assertEqual(change("preparing", eta="2026-02-31"), 400)
                self.assertEqual(change("preparing"), 303)
                self.assertEqual(
                    c.post(
                        "/admin/b2b/orders/update",
                        data=dict(
                            order_id=oid,
                            status="shipped",
                            vehicle="TEST-PLATE",
                            csrf_token=k,
                        ),
                        follow_redirects=False,
                    ).status_code,
                    303,
                )
                self.assertEqual(change("confirmed"), 409)
                self.assertEqual(
                    change("delivered", vehicle="TEST-PLATE", document_refs="<test>"),
                    303,
                )
                self.assertEqual(change("cancelled"), 409)
                c.cookies.clear()
                c.post(
                    "/b2b/login",
                    data=dict(
                        email="first@example.com",
                        password="customer-test-123",
                        csrf_token=csrf("/b2b/login"),
                    ),
                )
                result = c.get("/b2b/orders")
                self.assertEqual(result.text.count("Onaylandı"), 1)
                self.assertIn("Teslim edildi", result.text)
                self.assertIn("Yolda", result.text)
                self.assertIn("&lt;test&gt;", result.text)
                self.assertEqual(result.headers["Cache-Control"], "no-store")
                self.assertEqual(change("confirmed"), 401)
                self.assertIn("TEST-PLATE", c.get("/b2b/orders").text)
                c.post("/b2b/logout", data=dict(csrf_token=csrf("/b2b/account")))
                c.post(
                    "/b2b/login",
                    data=dict(
                        email="second@example.com",
                        password="customer-test-123",
                        csrf_token=csrf("/b2b/login"),
                    ),
                )
                self.assertNotIn(oid, c.get("/b2b/orders").text)


if __name__ == "__main__":
    unittest.main()

