import os
import re
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch
from fastapi.testclient import TestClient

class LogisticsTest(unittest.TestCase):
    def test_print_stamp_preserves_original_and_crops_blue_ink(self):
        from io import BytesIO
        from PIL import Image, ImageDraw
        from cmr_mark_display import print_stamp
        image=Image.new("RGB",(1000,1300),(184,177,158))
        draw=ImageDraw.Draw(image)
        draw.rectangle((0,0,999,120),fill=(140,45,35))
        for y in (600,630,660):
            for x in range(180,820,30):
                draw.rectangle((x,y,x+16,y+13),fill=(65,78,134))
        raw=BytesIO()
        image.save(raw,"PNG")
        original=raw.getvalue()
        result=print_stamp(original)
        self.assertNotEqual(result, original)
        with Image.open(BytesIO(result)) as display:
            self.assertLess(display.width,800)
            self.assertLess(display.height,200)
            self.assertGreaterEqual(min(display.getpixel((0,0))),245)
            self.assertTrue(any(b>r+40 and b>g+30 for r,g,b in display.getdata()))
        with Image.open(BytesIO(original)) as stored:
            self.assertEqual(stored.size,(1000,1300))
            self.assertEqual(stored.getpixel((0,0)),(140,45,35))
        # Do not guess a crop for monochrome or unrecognized art.
        gray=BytesIO()
        image.convert("L").save(gray,"PNG")
        self.assertEqual(print_stamp(gray.getvalue()),gray.getvalue())

    def test_cmr_padded_sender_marks_use_one_a4_page(self):
        from io import BytesIO
        from PIL import Image, ImageDraw
        from cmr_mark_display import fit_print_mark
        from cmr_pdf import make_pdf
        from cmr_layout import FIELDS
        def synthetic(shape):
            image=Image.new("RGB",(1500,1000),"white")
            draw=ImageDraw.Draw(image)
            if shape=="stamp":
                draw.rectangle((300,350,1200,650),outline="navy",width=12)
                draw.text((330,430),"TEST COMPANY",fill="navy")
            else:
                draw.line([(470,720),(530,300),(800,680),(1100,230)],fill="navy",width=9)
            raw=BytesIO()
            image.save(raw,"PNG")
            fitted=fit_print_mark(raw.getvalue())
            with Image.open(BytesIO(fitted)) as crop:
                self.assertLess(crop.width,1500)
                self.assertLess(crop.height,1000)
                self.assertTrue(any(b>r+40 for r,g,b in crop.getdata()))
            return fitted
        stamp,signature=synthetic("stamp"),synthetic("signature")
        v=dict(sender="TEST International Transport Co. (Ltd)\nNo. 20, Test Street, Test Country",
               consignee="TEST LONG COMPANY NAME IMPORT EXPORT TRADE AND INDUSTRY LIMITED COMPANY\nTest Address, 65400 Test City",
               carrier="TEST CARRIER",collection="Test place",destination="Test destination",
               packing="TANKER",cargo="TEST GOODS",statistical="1234567890",weight="23700",
               payment_terms="PAID",issue="Test date",plate="TEST123",delivery_confirmation="TEST ONLY")
        pdf=make_pdf(FIELDS,v,"CMR-TEST",mark=("consignee",stamp),sender_marks=(stamp,signature))
        self.assertEqual(len(re.findall(rb"/Type\s*/Page\b",pdf)),1)
        self.assertIn(b"/Subtype /Image",pdf)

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
                # Standalone CMR on an empty logistics database; never creates an order.
                from logistics_extra import CMR
                self.assertIn("Yeni CMR oluştur",admin.get(CMR).text)
                self.assertEqual(stranger.get(CMR,follow_redirects=False).status_code,303)
                new_url=CMR+"?new=1"
                self.assertIn("Bağımsız taşıma belgesi",admin.get(new_url).text)
                fields=dict(sender="Şirket İstanbul",consignee="Test consignee",carrier="Test carrier",plate="65 ACT 147",cargo="Çelik boru",collection="Van",destination="Mersin")
                self.assertEqual(admin.post(CMR,data={**fields,"csrf_token":"bad"}).status_code,403)
                self.assertEqual(stranger.post(CMR,data={**fields,"csrf_token":token(admin,new_url)}).status_code,401)
                result=post(admin,CMR,source=new_url,**fields)
                self.assertEqual(result.status_code,303)
                standalone=result.headers["location"]
                self.assertIn("65 ACT 147",admin.get(CMR).text)
                self.assertIn("Şirket İstanbul",admin.get(standalone).text)
                standalone_pdf=admin.get(standalone+"&pdf=1")
                self.assertEqual(standalone_pdf.status_code,200)
                self.assertTrue(standalone_pdf.content.startswith(b"%PDF-"))
                self.assertIn("attachment",standalone_pdf.headers["content-disposition"])
                self.assertEqual(stranger.get(standalone+"&pdf=1",follow_redirects=False).status_code,303)
                self.assertNotIn("taslak",standalone_pdf.headers["content-disposition"].lower())
                standalone_print=admin.get(standalone+"&print_view=1").text
                self.assertIn("CMR / CONSIGNMENT NOTE</h1>",standalone_print)
                self.assertIn("İmzasız çalışma nüshası",standalone_print)
                self.assertIn("بارنامه بین‌المللی حمل جاده‌ای",standalone_print)
                self.assertEqual(set(re.findall(r'data-box="(\d+)"',standalone_print)),set(map(str,range(1,25))))
                self.assertIn("Successive carriers",standalone_print)
                self.assertIn("حمل‌کنندگان بعدی",standalone_print)
                with app.db() as conn:
                    did,rev=conn.execute("SELECT id,revision FROM logistics_cmr_standalone").fetchone()
                    self.assertEqual(conn.execute("SELECT COUNT(*) FROM b2b_orders").fetchone()[0],0)
                result=post(admin,CMR,source=standalone,draft_id=did,revision=rev,**dict(fields,plate="65 XYZ 123"))
                self.assertEqual(result.status_code,303)
                self.assertIn("65 XYZ 123",admin.get(CMR).text)
                self.assertEqual(post(admin,CMR,source=standalone,draft_id=did,revision=rev,**fields).status_code,409)
                persian=post(admin,CMR,source=new_url,**dict(fields,plate="TEST 2",destination="تهران",packing="بشکه",volume="25",marks="TEST MARKS"))
                self.assertEqual(persian.status_code,303)
                fa_print=admin.get(persian.headers["location"]+"&print_view=1").text
                self.assertIn("تهران",fa_print)
                self.assertIn("بشکه",fa_print)
                self.assertIn("TEST MARKS",fa_print)
                self.assertTrue(admin.get(persian.headers["location"]+"&pdf=1").content.startswith(b"%PDF-"))
                self.assertIn("TEST 2",admin.get(CMR).text)
                with app.db() as conn:
                    self.assertEqual(conn.execute("SELECT COUNT(*) FROM logistics_cmr_standalone").fetchone()[0],2)
                    self.assertEqual(conn.execute("SELECT COUNT(*) FROM b2b_orders").fetchone()[0],0)
                # Private company profile, reusable image, explicit per-version placement.
                from cmr_profile import PROFILE
                import io
                from PIL import Image
                self.assertEqual(stranger.get(PROFILE,follow_redirects=False).status_code,303)
                self.assertIn("TOPRAK GRUP GLOBAL",admin.get(PROFILE).text)
                image=io.BytesIO()
                Image.new("RGB",(40,20),"navy").save(image,format="PNG")
                image=image.getvalue()
                params_profile=dict(csrf_token=token(admin,PROFILE),company="TEST Şirket",address="Van, Türkiye",role="sender")
                self.assertEqual(admin.post(PROFILE,data=params_profile,files={"image":("test.png",image,"image/png")},follow_redirects=False).status_code,400)
                bad=admin.post(PROFILE,data={**params_profile,"image_authorized":"yes"},files={"image":("invalid.jpg",b"invalid","image/jpeg")},follow_redirects=False)
                self.assertEqual(bad.status_code,400)
                self.assertIn("Dosyayı yeniden seçip kaydedin.",bad.text)
                self.assertIn("TEST Şirket",bad.text)
                # Typical high-resolution mobile JPEG, larger than the old limit.
                photo=io.BytesIO()
                Image.frombytes("RGB",(2300,1200),os.urandom(2300*1200*3)).save(photo,format="JPEG",quality=95)
                photo=photo.getvalue()
                self.assertGreater(len(photo),1024*1024)
                self.assertEqual(admin.post(PROFILE,data={**params_profile,"image_authorized":"yes"},files={"image":("phone.jpg",photo,"image/jpeg")},follow_redirects=False).status_code,303)
                with app.db() as conn:
                    stored=bytes(conn.execute("SELECT image FROM logistics_cmr_profile WHERE id=1").fetchone()[0])
                self.assertLessEqual(len(stored),2*1024*1024)
                with Image.open(io.BytesIO(stored)) as resized:
                    self.assertEqual(resized.format,"PNG")
                    self.assertLessEqual(max(resized.size),2000)

                self.assertIn("data:image/png;base64,",admin.get(PROFILE).text)
                self.assertIn("TEST Şirket",admin.get(new_url).text)
                self.assertIn("Van, Türkiye",admin.get(new_url).text)
                self.assertNotIn("data:image/png;base64,",stranger.get(PROFILE,follow_redirects=False).text)
                unmatched=admin.get(standalone).text
                for role in ("sender","carrier","consignee"):
                    self.assertIn(f'<option value="{role}" data-match="no">',unmatched)
                self.assertIn('id="cmr-apply-mark" disabled',unmatched)
                self.assertIn('id="cmr-fill-company-bottom"',unmatched)
                result=post(admin,CMR,source=new_url,sender="TEST Şirket\r\nVan, Türkiye",consignee="TEST Alıcı",carrier="TEST Nakliyeci",plate="TEST PROFILE")
                self.assertEqual(result.status_code,303)
                document=result.headers["location"]
                with app.db() as conn:
                    did,rev=conn.execute("SELECT id,revision FROM logistics_cmr_standalone WHERE fields LIKE %s",("%TEST PROFILE%",)).fetchone()
                    profile_rev=conn.execute("SELECT revision FROM logistics_cmr_profile WHERE id=1").fetchone()[0]
                matched=admin.get(document).text
                self.assertIn('<option value="sender" data-match="yes" selected>',matched)
                self.assertIn('<option value="carrier" data-match="no">',matched)
                self.assertIn('<option value="consignee" data-match="no">',matched)
                self.assertNotIn('id="cmr-apply-mark" disabled',matched)
                mark_url=CMR+"/visual-mark"
                mark_data=dict(draft_id=did,revision=rev,profile_revision=profile_rev,role="sender",confirm="yes")
                self.assertNotIn("data:image/png;base64,",admin.get(document+"&print_view=1").text)
                self.assertEqual(stranger.post(mark_url,data={**mark_data,"csrf_token":token(admin,document)}).status_code,401)
                self.assertEqual(post(admin,mark_url,source=document,**dict(mark_data,role="carrier")).status_code,400)
                self.assertEqual(post(admin,mark_url,source=document,**dict(mark_data,confirm="")).status_code,400)
                self.assertEqual(post(admin,mark_url,source=document,**mark_data).status_code,303)
                printed=admin.get(document+"&print_view=1").text
                self.assertIn("data:image/png;base64,",printed)
                self.assertIn("Güvenli elektronik imza değildir",printed)
                self.assertIn("Orijinal kaşeyi göster",printed)
                original_print=admin.get(document+"&print_view=1&original_mark=1").text
                self.assertIn("İyileştirilmiş kaşe",original_print)
                self.assertIn("data:image/png;base64,",original_print)
                self.assertTrue(admin.get(document+"&pdf=1&original_mark=1").content.startswith(b"%PDF-"))
                self.assertTrue(admin.get(document+"&pdf=1").content.startswith(b"%PDF-"))
                self.assertEqual(post(admin,mark_url,source=document,**mark_data).status_code,409)
                # Editing invalidates the mark without attaching it to the new version.
                self.assertEqual(post(admin,CMR,source=document,draft_id=did,revision=rev,sender="TEST Şirket\nVan, Türkiye",consignee="TEST Alıcı",carrier="TEST Nakliyeci",plate="TEST EDIT").status_code,303)
                self.assertNotIn("data:image/png;base64,",admin.get(document+"&print_view=1").text)
                # Registered sender, separate images, own company on different role.
                from cmr_sender import PROFILE as SENDER_PROFILE, APPLY as SENDER_APPLY
                self.assertEqual(stranger.get(SENDER_PROFILE,follow_redirects=False).status_code,303)
                self.assertIn("Gönderici firma ve imza ayarları",admin.get(SENDER_PROFILE).text)
                sender_data=dict(csrf_token=token(admin,SENDER_PROFILE),company="TEST Partner",address="TEST Iran")
                sender_files={"stamp":("stamp.png",image,"image/png"),"signature":("signature.png",image,"image/png")}
                self.assertEqual(admin.post(SENDER_PROFILE,data=sender_data,files=sender_files,follow_redirects=False).status_code,400)
                self.assertEqual(admin.post(SENDER_PROFILE,data={**sender_data,"authorized":"yes"},files=sender_files,follow_redirects=False).status_code,303)
                with app.db() as conn:
                    sender_rev=conn.execute("SELECT revision FROM logistics_cmr_sender_profile WHERE id=1").fetchone()[0]
                bad_identity={**sender_data,"authorized":"yes","revision":sender_rev,"company":"TEST Other"}
                self.assertEqual(admin.post(SENDER_PROFILE,data=bad_identity,follow_redirects=False).status_code,400)
                new_fields=dict(sender="TEST Partner\r\nTEST Iran",consignee="TEST Şirket\nVan, Türkiye",carrier="TEST Nakliye",plate="TEST DUAL")
                response=post(admin,CMR,source=new_url,**new_fields)
                self.assertEqual(response.status_code,303)
                dual=response.headers["location"]
                with app.db() as conn:
                    dual_id,dual_rev=conn.execute("SELECT id,revision FROM logistics_cmr_standalone WHERE fields LIKE %s",("%TEST DUAL%",)).fetchone()
                sender_apply=dict(draft_id=dual_id,revision=dual_rev,profile_revision=sender_rev,confirm="yes")
                self.assertIn("Gönderici kaşe ve imzasını ekle",admin.get(dual).text)
                self.assertNotIn("data:image/png;base64,",admin.get(dual+"&print_view=1").text)
                self.assertEqual(stranger.post(SENDER_APPLY,data={**sender_apply,"csrf_token":token(admin,dual)}).status_code,401)
                self.assertEqual(post(admin,SENDER_APPLY,source=dual,**dict(sender_apply,confirm="")).status_code,400)
                self.assertEqual(post(admin,SENDER_APPLY,source=dual,**dict(sender_apply,profile_revision="wrong")).status_code,409)
                self.assertEqual(post(admin,SENDER_APPLY,source=dual,**sender_apply).status_code,303)
                self.assertEqual(post(admin,SENDER_APPLY,source=dual,**sender_apply).status_code,409)
                own_data=dict(draft_id=dual_id,revision=dual_rev,profile_revision=profile_rev,role="consignee",confirm="yes")
                self.assertEqual(post(admin,mark_url,source=dual,**own_data).status_code,303)
                dual_print=admin.get(dual+"&print_view=1").text
                self.assertIn('alt="Gönderici kaşesi"',dual_print)
                self.assertIn('alt="Gönderici imzası"',dual_print)
                self.assertIn('alt="Şirket kaşe/imza görseli"',dual_print)
                self.assertEqual(dual_print.count("data:image/png;base64,"),3)
                self.assertTrue(admin.get(dual+"&pdf=1").content.startswith(b"%PDF-"))
                self.assertEqual(post(admin,CMR,source=dual,draft_id=dual_id,revision=dual_rev,**dict(new_fields,sender="TEST Wrong")).status_code,303)
                self.assertNotIn("data:image/png;base64,",admin.get(dual+"&print_view=1").text)
                with app.db() as conn:
                    edited_rev=conn.execute("SELECT revision FROM logistics_cmr_standalone WHERE id=%s",(dual_id,)).fetchone()[0]
                self.assertEqual(post(admin,SENDER_APPLY,source=dual,**dict(sender_apply,revision=edited_rev)).status_code,400)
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

                # CMR draft and print remain private, and no false signature/document is generated.
                from logistics_extra import CMR,REPORT,MAIL
                draft_url=CMR+"?order_id="+oid
                self.assertEqual(stranger.get(draft_url,follow_redirects=False).status_code,303)
                self.assertIn("CMR",admin.get(draft_url).text)
                draft=post(admin,CMR,source=draft_url,order_id=oid,sender="Test sender",consignee="Test receiver",carrier="Test carrier",cargo="<script>cargo</script>")
                self.assertEqual(draft.status_code,303)
                saved=draft.headers["location"]
                self.assertIn("Test sender",admin.get(saved).text)
                self.assertIn(oid,admin.get(CMR).text)
                self.assertIn("65 XYZ 123",admin.get(CMR).text)
                printed=admin.get(saved+"&print_view=1")
                self.assertIn("CMR / CONSIGNMENT NOTE</h1>",printed.text)
                self.assertIn("İmzasız çalışma nüshası",printed.text)
                self.assertIn("&lt;script&gt;cargo&lt;/script&gt;",printed.text)
                self.assertEqual(stranger.get(saved+"&print_view=1",follow_redirects=False).status_code,303)
                # POD upload, notification queues and four-language route links.
                with app.db() as conn:
                    conn.execute("UPDATE b2b_identity SET verified=1 WHERE email=%s",("freight@example.com",))
                with patch.object(delivery,"configured",return_value=True):
                    self.assertEqual(admin.post(path,data=dict(params,kind="POD"),files={"file":("pod.pdf",pdf,"application/pdf")},follow_redirects=False).status_code,303)
                    self.assertEqual(admin.post(ROOT,data=milestone("note",loc="TEST Mersin"),follow_redirects=False).status_code,303)
                    with app.db() as conn:
                        kinds=conn.execute("SELECT kind FROM b2b_mail WHERE email=%s",("freight@example.com",)).fetchall()
                    self.assertIn(("logistics_document",),kinds)
                    self.assertIn(("logistics_update",),kinds)
                    with patch.object(delivery,"send") as send:
                        self.assertEqual(post(admin,MAIL,source=MAIL).status_code,303)
                        self.assertEqual(send.call_args.args[1],delivery.MAILBOX)
                        self.assertIn("Sağlayıcı kabul etti",admin.get(MAIL).text)
                for lang in ("tr","en","fa","ar"):
                    self.assertIn("https://www.google.com/maps/dir/?api=1",user.get(customer_tracking+"&lang="+lang).text)
                self.assertEqual(stranger.get(REPORT,follow_redirects=False).status_code,303)
                self.assertIn(oid,admin.get(REPORT).text)
                self.assertIn(oid,admin.get(REPORT+"?export=csv").text)
                self.assertEqual(admin.get(REPORT+"?start=2026-01-01&end=2027-12-30").status_code,400)
