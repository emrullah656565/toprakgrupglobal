import os
import re
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch
from fastapi.testclient import TestClient

class LogisticsTest(unittest.TestCase):
    def test_freight_offer_order_documents(self):
        import app, delivery, payments
        with tempfile.TemporaryDirectory() as d:
            url=""
            if os.getenv("B2B_TEMP_POSTGRES")=="1":
                import pgserver
                pg=pgserver.get_server(d+"/pgdata")
                url=pg.get_uri()
            with patch.dict(os.environ,{"SQLITE_PATH":d+"/db"}), patch.object(app,"DATABASE_URL",url), patch.object(app,"INITIAL_USER","logadmin"), patch.object(app,"INITIAL_PASSWORD","logistics-admin-test"), patch.object(delivery,"configured",return_value=False), patch.object(payments,"config",return_value=None), TestClient(app.app,base_url="https://testserver") as admin, TestClient(app.app,base_url="https://testserver") as user, TestClient(app.app,base_url="https://testserver") as stranger:
                def token(c,path):
                    return re.search(r'name="csrf_token" value="([^"]+)"',c.get(path).text)[1]
                def post(c,path,source=None,**data):
                    return c.post(path,data={"csrf_token":token(c,source or path),**data},follow_redirects=False)
                for client,email in [(user,"freight@example.com"),(stranger,"other@example.com")]:
                    self.assertEqual(post(client,"/b2b/register",company="TEST freight",email=email,password="freight-test-pass").status_code,303)
                    self.assertEqual(post(client,"/b2b/login",email=email,password="freight-test-pass").status_code,303)
                self.assertEqual(post(admin,"/admin/login",username="logadmin",password="logistics-admin-test").status_code,303)
                self.assertEqual(stranger.get("/admin/logistics",follow_redirects=False).status_code,303)
                data=dict(company="TEST freight",email="spoof@example.com",origin="Van",destination="Mersin",cargo="Steel <script>",weight="24000",volume="60",packages="12",mode="FTL",equipment="Truck",terms="FCA")
                self.assertEqual(user.post("/b2b/logistics",data={**data,"csrf_token":"bad"}).status_code,403)
                self.assertEqual(post(user,"/b2b/logistics",**dict(data,weight="NaN")).status_code,400)
                self.assertEqual(post(user,"/b2b/logistics",**data).status_code,200)
                with app.db() as conn:
                    key=conn.execute("SELECT token_hash FROM logistics_requests").fetchone()[0]
                    self.assertEqual(conn.execute("SELECT email FROM b2b_rfq").fetchone()[0],"freight@example.com")
                panel=admin.get("/admin/logistics").text
                self.assertIn("Van",panel)
                self.assertIn("Steel &lt;script&gt;",panel)
                self.assertNotIn("Steel <script>",panel)
                self.assertNotIn("Van",admin.get("/admin/logistics?state=closed").text)
                offer="/admin/b2b/offer?key="+key
                self.assertEqual(post(admin,offer,key=key,amount="800",currency="USD",valid_until=(date.today()+timedelta(days=7)).isoformat(),notes="Freight").status_code,303)
                with app.db() as conn:
                    revision=conn.execute("SELECT revision FROM b2b_offers").fetchone()[0]
                self.assertEqual(post(user,"/b2b/offer/decision",source="/b2b/logistics",key=key,revision=revision,decision="accepted").status_code,303)
                self.assertEqual(post(admin,"/admin/b2b/orders/create",source="/admin/b2b/orders",key=key).status_code,303)
                with app.db() as conn:
                    oid=conn.execute("SELECT order_id FROM b2b_orders").fetchone()[0]
                self.assertIn(oid,user.get("/b2b/orders").text)
                self.assertIn("logistics/documents",user.get("/b2b/orders").text)
                path="/admin/logistics/documents?order_id="+oid
                params={"csrf_token":token(admin,path),"order_id":oid,"kind":"CMR"}
                self.assertEqual(admin.post(path,data=params,files={"file":("fake.pdf",b"not pdf","application/pdf")}).status_code,400)
                pdf=b"%PDF-1.4\n% TEST freight document\n%%EOF"
                self.assertEqual(admin.post(path,data=params,files={"file":("cmr.pdf",pdf,"application/pdf")},follow_redirects=False).status_code,303)
                with app.db() as conn:
                    doc=conn.execute("SELECT id FROM logistics_documents").fetchone()[0]
                url="/b2b/logistics/documents/"+doc
                self.assertEqual(user.get(url).content,pdf)
                self.assertEqual(stranger.get(url).status_code,404)
                self.assertEqual(stranger.get("/b2b/logistics/documents?order_id="+oid).status_code,404)
                self.assertEqual(stranger.get("/admin/logistics/documents/"+doc).status_code,401)
                # Shipment milestone workflow; only the owning customer sees location information.
                from logistics_tracking import ROOT, CUSTOMER
                import secrets
                tracking=ROOT+"?order_id="+oid
                customer_tracking=CUSTOMER+"?order_id="+oid
                def milestone(kind,loc="TEST Van",event_id=None,**extra):
                    return dict(csrf_token=token(admin,tracking),order_id=oid,event_id=event_id or secrets.token_hex(16),
                                kind=kind,location=loc,**extra)
                self.assertEqual(stranger.get(tracking,follow_redirects=False).status_code,303)
                self.assertEqual(stranger.get(customer_tracking).status_code,404)
                self.assertEqual(stranger.post(ROOT,data=milestone("loading")).status_code,401)
                self.assertEqual(admin.post(ROOT,data=dict(milestone("loading"),csrf_token="bad")).status_code,403)
                self.assertEqual(admin.post(ROOT,data=milestone("delivered")).status_code,409)
                self.assertEqual(admin.post(ROOT,data=milestone("loading",eta="not-date")).status_code,400)
                self.assertEqual(admin.post(ROOT,data=milestone("loading"),follow_redirects=False).status_code,303)
                departure=milestone("departed",loc="TEST Van, Türkiye",eta="2027-01-15")
                self.assertEqual(admin.post(ROOT,data=departure,follow_redirects=False).status_code,303)
                self.assertEqual(admin.post(ROOT,data=departure,follow_redirects=False).status_code,303)
                self.assertEqual(admin.post(ROOT,data=milestone("loading"),follow_redirects=False).status_code,409)
                self.assertEqual(admin.post(ROOT,data=milestone("border",loc="TEST border",customer_note="<script>private</script>"),follow_redirects=False).status_code,303)
                self.assertEqual(admin.post(ROOT,data=milestone("customs",loc="TEST customs"),follow_redirects=False).status_code,303)
                self.assertEqual(admin.post(ROOT,data=milestone("delay",loc="TEST customs"),follow_redirects=False).status_code,303)
                with app.db() as conn:
                    self.assertEqual(conn.execute("SELECT status,eta FROM b2b_orders WHERE order_id=%s",(oid,)).fetchone(),("shipped","2027-01-15"))
                    self.assertEqual(conn.execute("SELECT COUNT(*) FROM logistics_tracking_events WHERE id=%s",(departure["event_id"],)).fetchone()[0],1)
                for lang in ("tr","en","fa","ar"):
                    page=user.get(customer_tracking+"&lang="+lang).text
                    self.assertIn("TEST customs",page)
                    self.assertIn("2027-01-15",page)
                    self.assertIn("&lt;script&gt;private&lt;/script&gt;",page)
                    self.assertNotIn("<script>private</script>",page)
                    self.assertIn('lang="'+lang+'"',page)
                self.assertIn("/b2b/logistics/tracking",user.get("/b2b/orders").text)
                self.assertEqual(admin.post(ROOT,data=milestone("delivered",loc="TEST Mersin"),follow_redirects=False).status_code,303)
                self.assertEqual(admin.post(ROOT,data=milestone("departed"),follow_redirects=False).status_code,409)
                self.assertEqual(admin.post(ROOT,data=milestone("note",loc="TEST Mersin"),follow_redirects=False).status_code,303)
                with app.db() as conn:
                    self.assertEqual(conn.execute("SELECT status FROM b2b_orders WHERE order_id=%s",(oid,)).fetchone()[0],"delivered")
                    self.assertEqual(conn.execute("SELECT COUNT(*) FROM b2b_events WHERE order_id=%s AND status='delivered'",(oid,)).fetchone()[0],1)
                    self.assertEqual(conn.execute("SELECT COUNT(*) FROM logistics_tracking_events WHERE order_id=%s",(oid,)).fetchone()[0],7)
                self.assertIn("TEST Mersin",admin.get(ROOT).text)
