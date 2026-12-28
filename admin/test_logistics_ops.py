import os
import re
import tempfile
import time
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from logistics_ops import ROOT

class OperationsTest(unittest.TestCase):
    def test_registry_dispatch_finance_and_admin_only(self):
        import app, delivery
        with tempfile.TemporaryDirectory() as d:
            url=""
            if os.getenv("B2B_TEMP_POSTGRES")=="1":
                import pgserver
                pg=pgserver.get_server(d+"/pgdata")
                url=pg.get_uri()
            with patch.dict(os.environ,{"SQLITE_PATH":d+"/db"}), patch.object(app,"DATABASE_URL",url), patch.object(app,"INITIAL_USER","ops-admin"), patch.object(app,"INITIAL_PASSWORD","operations-test-pass"), patch.object(delivery,"configured",return_value=False), TestClient(app.app,base_url="https://testserver") as admin, TestClient(app.app,base_url="https://testserver") as buyer:
                def token(c,path):
                    return re.search(r'name="csrf_token" value="([^"]+)"',c.get(path).text)[1]
                def post(path,**data):
                    return admin.post(path,data={"csrf_token":token(admin,ROOT),**data},follow_redirects=False)
                self.assertEqual(admin.post("/admin/login",data={"csrf_token":token(admin,"/admin/login"),"username":"ops-admin","password":"operations-test-pass"},follow_redirects=False).status_code,303)
                self.assertEqual(buyer.get(ROOT,follow_redirects=False).status_code,303)
                # Aggregate mail diagnostics must not expose addresses or action tokens.
                with app.db() as c:
                    now=int(time.time())
                    for mid,kind,due,attempts in (
                            ("private-queued","staff_received",now,0),
                            ("private-retry","staff_received",now+30,2),
                            ("private-failed","staff_received",now+30,6),
                            ("private-sent","verify",now+600,6),
                            ("private-expired","reset",now-1,1)):
                        expires=now-1 if mid=="private-expired" else now+600
                        c.execute("INSERT INTO b2b_mail(mid,email,kind,detail,lang,expires,due,attempts) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                                  (mid,"private@example.invalid",kind,"","tr",expires,due,attempts))
                with patch.object(delivery,"brevo_configured",return_value=True):
                    mail_page=admin.get("/admin/logistics/mail").text
                self.assertIn("Sağlayıcı: Brevo",mail_page)
                self.assertIn("tekrar denenecek: <strong>2</strong>",mail_page)
                self.assertIn("Yeniden denenmeyecek: <strong>1</strong>",mail_page)
                self.assertIn("hesap bağlantıları: <strong>1</strong>",mail_page)
                self.assertNotIn("private@example.invalid",mail_page)
                self.assertNotIn("private-sent",mail_page)
                self.assertEqual(buyer.get("/admin/logistics/mail",follow_redirects=False).status_code,303)

                self.assertEqual(buyer.post(ROOT+"/registry",data={"csrf_token":"bad","view":"carriers","name":"fake"}).status_code,401)
                self.assertEqual(admin.post(ROOT+"/registry",data={"csrf_token":"bad","view":"carriers","name":"fake"}).status_code,403)
                self.assertEqual(post(ROOT+"/registry",view="carriers",name="TEST carrier A",phone="555100",contact="Dispatcher").status_code,303)
                self.assertEqual(post(ROOT+"/registry",view="carriers",name="TEST carrier B").status_code,303)
                with app.db() as c:
                    a=c.execute("SELECT id FROM logistics_carriers WHERE name=%s",("TEST carrier A",)).fetchone()[0]
                    b=c.execute("SELECT id FROM logistics_carriers WHERE name=%s",("TEST carrier B",)).fetchone()[0]
                self.assertIn("TEST carrier A",admin.get(ROOT+"?view=carriers").text)
                self.assertEqual(post(ROOT+"/registry",view="vehicles",carrier_id=a,plate="65 AB 123",vehicle_type="Tenteli",capacity="24 t").status_code,303)
                self.assertEqual(post(ROOT+"/registry",view="vehicles",carrier_id=b,plate="65ab123",vehicle_type="TIR").status_code,409)
                self.assertEqual(post(ROOT+"/registry",view="drivers",carrier_id=a,name="PRIVATE test driver").status_code,303)
                self.assertIn("65AB123",admin.get(ROOT+"?view=vehicles").text)
                self.assertIn("PRIVATE test driver",admin.get(ROOT+"?view=drivers").text)
                with app.db() as c:
                    v=c.execute("SELECT id FROM logistics_vehicles").fetchone()[0]
                    driver=c.execute("SELECT id FROM logistics_drivers").fetchone()[0]
                    # Disposable fixture, never touches production DB.
                    for key,oid in [("fixture1","TGG-OPS1"),("fixture2","TGG-OPS2"),("fixture3","TGG-GENERIC")]:
                        c.execute("INSERT INTO b2b_rfq(token_hash,company,email,products,destination,terms,status) VALUES (%s,%s,%s,%s,%s,%s,%s)",(key,"TEST company","buyer@example.com","Freight","Mersin","FCA","quoted"))
                        c.execute("INSERT INTO b2b_orders(order_id,token_hash) VALUES (%s,%s)",(oid,key))
                        if key!="fixture3":
                            c.execute("INSERT INTO logistics_requests(token_hash,origin,destination,cargo,weight,volume,packages,mode,equipment,ready,notes) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",(key,"Van","Mersin","Steel","24000","","","FTL","","",""))
                self.assertEqual(admin.get(ROOT+"/shipment?order_id=TGG-GENERIC").status_code,404)
                self.assertEqual(buyer.get(ROOT+"/shipment?order_id=TGG-OPS1",follow_redirects=False).status_code,303)
                assignment=dict(order_id="TGG-OPS1",carrier_id=a,vehicle_id=v,driver_id=driver)
                self.assertEqual(post(ROOT+"/dispatch",**dict(assignment,carrier_id=b)).status_code,400)
                self.assertEqual(post(ROOT+"/dispatch",**assignment).status_code,303)
                self.assertEqual(post(ROOT+"/dispatch",**assignment).status_code,409)
                self.assertEqual(post(ROOT+"/dispatch",order_id="TGG-OPS1",carrier_id=b).status_code,303)
                page=admin.get(ROOT+"/shipment?order_id=TGG-OPS1").text
                self.assertIn("PRIVATE test driver",page)
                self.assertIn("65AB123",page)
                with app.db() as c:
                    dispatch_id=c.execute("SELECT id FROM logistics_dispatches WHERE vehicle_id=%s",(v,)).fetchone()[0]
                self.assertEqual(post(ROOT+"/dispatch/archive",order_id="TGG-OPS2",id=dispatch_id).status_code,404)
                self.assertEqual(post(ROOT+"/dispatch/archive",order_id="TGG-OPS1",id=dispatch_id).status_code,303)
                finance=dict(order_id="TGG-OPS1",currency="USD",stage="estimated",revenue="1000",freight="600",fuel="50.50",tolls="25",insurance="0",other="24.50")
                self.assertEqual(post(ROOT+"/finance",**dict(finance,fuel="NaN")).status_code,400)
                self.assertEqual(post(ROOT+"/finance",**dict(finance,currency="INVALID")).status_code,400)
                self.assertEqual(post(ROOT+"/finance",**finance).status_code,303)
                self.assertEqual(post(ROOT+"/finance",**finance).status_code,409)
                page=admin.get(ROOT+"/shipment?order_id=TGG-OPS1").text
                self.assertIn("300,00 USD",page)
                self.assertIn("30.00",page)
                with app.db() as c:
                    rev=c.execute("SELECT revision FROM logistics_finance WHERE order_id=%s",("TGG-OPS1",)).fetchone()[0]
                self.assertEqual(post(ROOT+"/finance",**dict(finance,revision=rev,stage="actual",revenue="500")).status_code,303)
                self.assertIn("-200,00 USD",admin.get(ROOT+"/shipment?order_id=TGG-OPS1").text)
                self.assertEqual(post(ROOT+"/finance",**dict(finance,order_id="TGG-OPS2",currency="EUR")).status_code,303)
                index=admin.get(ROOT).text
                self.assertIn("USD",index)
                self.assertIn("EUR",index)
                self.assertNotIn("TGG-GENERIC",index)
                self.assertEqual(post(ROOT+"/registry",view="carriers",id=a,name="TEST carrier A",active="0").status_code,303)
                self.assertEqual(post(ROOT+"/dispatch",**assignment).status_code,400)
                self.assertNotIn("PRIVATE test driver",buyer.get("/b2b/orders").text)
