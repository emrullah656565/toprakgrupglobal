"""Regression tests for commercial offers and production mail fail-closed behavior."""
import os
import hashlib
import hmac
import re
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch
from fastapi.testclient import TestClient


class OfferTests(unittest.TestCase):
    def test_offer_acceptance_and_ownership(self):
        import app, delivery, payments
        with tempfile.TemporaryDirectory() as d:
            url = ""
            if os.getenv("B2B_TEMP_POSTGRES") == "1":
                import pgserver
                pg = pgserver.get_server(d + "/pgdata")
                url = pg.get_uri()
            with patch.dict(os.environ, {"SQLITE_PATH":d+"/database"}), patch.object(app,"DATABASE_URL",url), patch.object(app,"INITIAL_PASSWORD","offer-test-password"), patch.object(app,"INITIAL_USER","offer-admin"), patch.object(delivery,"configured",return_value=False), TestClient(app.app,base_url="https://testserver") as admin, TestClient(app.app,base_url="https://testserver") as buyer, TestClient(app.app,base_url="https://testserver") as stranger:
                def post(client,path,**data):
                    match=re.search(r'name="csrf_token" value="([^"]+)"',client.get(path).text)
                    token=(match or re.search(r'name="csrf_token" value="([^"]+)"',client.get("/admin/b2b?view=tests").text))[1]
                    return client.post(path,data={"csrf_token":token,**data},follow_redirects=False)
                def signup(client,email):
                    auth={"email":email,"password":"offer-test-password"}
                    self.assertEqual(post(client,"/b2b/register",company="Company",**auth).status_code,303)
                    self.assertEqual(post(client,"/b2b/login",**auth).status_code,303)
                signup(buyer,"buyer@example.com")
                signup(stranger,"other@example.com")
                self.assertEqual(post(admin,"/admin/login",username="offer-admin",password="offer-test-password").status_code,303)
                self.assertEqual(post(buyer,"/b2b/rfq",company="Buyer",email="buyer@example.com",products="GPPS 24 MT",destination="Mersin",terms="CIF").status_code,200)
                with app.db() as conn:
                    key=conn.execute("SELECT token_hash FROM b2b_rfq").fetchone()[0]
                path="/admin/b2b/offer?key="+key
                today=(date.today()+timedelta(days=7)).isoformat()
                info={"key":key,"amount":"21000.00","currency":"USD","valid_until":today,"notes":"CIF Mersin; test terms <script>"}
                self.assertEqual(post(admin,path,**dict(info,amount="NaN")).status_code,400)
                self.assertEqual(post(admin,path,**info).status_code,303)
                self.assertIn("21000.00 USD",buyer.get("/b2b/account").text)
                self.assertIn("&lt;script&gt;",buyer.get("/b2b/account").text)
                self.assertNotIn("21000.00 USD",stranger.get("/b2b/account").text)
                def order():
                    token=re.search('name="csrf_token" value="([^"]+)"',admin.get("/admin/b2b?view=tests").text)[1]
                    return admin.post("/admin/b2b/orders/create",data={"key":key,"csrf_token":token},follow_redirects=False)
                self.assertEqual(order().status_code,409)
                self.assertEqual(buyer.get("/b2b/proforma?key="+key).status_code,404)
                with app.db() as conn:
                    rev=conn.execute("SELECT revision FROM b2b_offers").fetchone()[0]
                self.assertEqual(post(admin,path,**dict(info,amount="20500.00")).status_code,303)
                with app.db() as conn:
                    revision=conn.execute("SELECT revision FROM b2b_offers").fetchone()[0]
                def decide(client,revision):
                    token=re.search('name="csrf_token" value="([^"]+)"',client.get("/b2b/rfq").text)[1]
                    return client.post("/b2b/offer/decision",data={"key":key,"revision":revision,"decision":"accepted","csrf_token":token},follow_redirects=False)
                self.assertEqual(decide(stranger,revision).status_code,409)
                self.assertEqual(decide(buyer,rev).status_code,409)
                self.assertEqual(decide(buyer,revision).status_code,303)
                pf="/b2b/proforma?key="+key
                self.assertEqual(stranger.get(pf).status_code,404)
                pdf=buyer.get(pf)
                self.assertEqual(pdf.status_code,200)
                self.assertTrue(pdf.content.startswith(b"%PDF"))
                self.assertEqual(pdf.headers["cache-control"],"private, no-store")
                self.assertEqual(admin.get("/admin/b2b/proforma?key="+key).status_code,200)
                self.assertEqual(stranger.get("/admin/b2b/reports").status_code,401)
                self.assertIn("Satış raporları",admin.get("/admin/b2b/reports").text)

                self.assertEqual(decide(buyer,revision).status_code,409)
                self.assertEqual(post(admin,path,**info).status_code,409)
                # Payment tests use only a mocked iyzico connection; no money or card details.
                self.assertNotIn("/b2b/payment/start",buyer.get("/b2b/account").text)
                secret="test-only-payment-secret"
                cfg=("sandbox","test-api",secret,{"USD"})
                calls=[]
                provider={"amount":"1.00"}
                def sign(result,fields):
                    result["signature"]=hmac.new(secret.encode(),":".join(payments.sig_value(k,result[k]) for k in fields).encode(),hashlib.sha256).hexdigest()
                    return result
                def iyz_call(settings,path,payload):
                    calls.append(path)
                    if path==payments.INIT:
                        self.assertEqual(payload["price"],"20500.00")
                        self.assertEqual(payload["currency"],"USD")
                        self.assertEqual(payload["enabledInstallments"],[1])
                        provider["conversation"]=payload["conversationId"]
                        return sign({"status":"success","conversationId":provider["conversation"],"token":"sandbox-token","paymentPageUrl":"https://sandbox-cpp.iyzipay.com/test"},payments.INIT_FIELDS)
                    return sign({"status":"success","paymentStatus":"SUCCESS","paymentId":"p-test-1","fraudStatus":1,
                        "currency":"USD","basketId":provider["conversation"],"conversationId":provider["conversation"],
                        "paidPrice":provider["amount"],"price":provider["amount"],"token":"sandbox-token",
                        "itemTransactions":[{"itemId":provider["conversation"],"paymentTransactionId":"tx-test"}]},payments.RESULT_FIELDS)
                with patch.object(payments,"config",return_value=cfg), patch.object(payments,"call",side_effect=iyz_call):
                    self.assertIn("/b2b/payment/start",buyer.get("/b2b/account").text)
                    self.assertNotIn("/b2b/payment/start",stranger.get("/b2b/account").text)
                    payment_path="/b2b/payment/start?key="+key
                    self.assertEqual(stranger.get(payment_path).status_code,404)
                    page=buyer.get(payment_path)
                    self.assertIn("TEST ORTAMI",page.text)
                    csrf=re.search(r'name="csrf_token" value="([^"]+)"',page.text)[1]
                    values={"key":key,"csrf_token":csrf,"name":"Test","surname":"Buyer","identity_number":"TEST-ID",
                        "phone":"+905000000000","billing_address":"Test address","billing_city":"Van","billing_country":"Turkey",
                        "shipping_address":"Test destination","shipping_city":"Mersin","shipping_country":"Turkey","consent":"yes"}
                    result=buyer.post("/b2b/payment/start",data=values,follow_redirects=False)
                    self.assertEqual(result.status_code,303)
                    self.assertEqual(result.headers["location"],"https://sandbox-cpp.iyzipay.com/test")
                    self.assertEqual(buyer.post("/b2b/payment/start",data=values,follow_redirects=False).status_code,303)
                    self.assertEqual(calls.count(payments.INIT),1)
                    self.assertEqual(buyer.post("/b2b/payment/webhook",json={},follow_redirects=False).status_code,400)
                    buyer.post("/b2b/payment/callback",data={"token":"forged"},follow_redirects=False)
                    buyer.post("/b2b/payment/callback",data={"token":"sandbox-token"},follow_redirects=False)
                    with app.db() as conn:
                        self.assertEqual(conn.execute("SELECT state FROM b2b_payments").fetchone()[0],"checkout")
                    provider["amount"]="20500.00"
                    buyer.post("/b2b/payment/callback",data={"token":"sandbox-token"},follow_redirects=False)
                    buyer.post("/b2b/payment/callback",data={"token":"sandbox-token"},follow_redirects=False)
                    with app.db() as conn:
                        self.assertEqual(conn.execute("SELECT mode,state,payment_id FROM b2b_payments").fetchone(),("sandbox","paid","p-test-1"))
                        self.assertEqual(conn.execute("SELECT count(*) FROM audit_log WHERE action='payment.sandbox.paid'").fetchone()[0],1)
                    self.assertIn("Ödeme sağlayıcı tarafından doğrulandı",buyer.get("/b2b/account").text)
                    self.assertIn("TEST (tahsilat yok)",admin.get(path).text)
                self.assertEqual(order().status_code,303)
                self.assertIn("TGG-",buyer.get("/b2b/orders").text)
                self.assertNotIn("TGG-",stranger.get("/b2b/orders").text)
                # Simulate an outage on Render; previously unverified test accounts must lose access.
                with patch.dict(os.environ,{"RENDER":"true"}):
                    self.assertEqual(buyer.get("/b2b/account",follow_redirects=False).status_code,303)
                    self.assertEqual(post(buyer,"/b2b/login",email="buyer@example.com",password="offer-test-password").status_code,403)
                self.assertEqual(admin.get("/openapi.json").status_code,404)
                with app.db() as conn:
                    conn.execute("INSERT INTO settings(key,value) VALUES ('internal-test','must not leak')")
                self.assertNotIn("internal-test",admin.get("/api/public/content").json()["company"])

