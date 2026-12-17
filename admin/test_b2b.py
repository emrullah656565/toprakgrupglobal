import os, tempfile, re, unittest
from pathlib import Path
from fastapi.testclient import TestClient
class RFQTest(unittest.TestCase):
    def test_flow(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ["DATABASE_URL"]=""
            os.environ["SQLITE_PATH"]=str(Path(d)/"test.db")
            os.environ["ADMIN_INITIAL_PASSWORD"]="test-only-password-123"
            os.environ["ADMIN_USERNAME"]="testadmin"
            from app import app
            with TestClient(app,base_url="https://testserver") as c:
                def csrf(path):
                    return re.search(r'name="csrf_token" value="([^"]+)"',c.get(path).text).group(1)
                self.assertEqual(c.get("/health").status_code,200)
                prefill=c.get("/b2b/rfq",params={"products":"GPPS 24 ton <script>"})
                self.assertIn("GPPS 24 ton &lt;script&gt;",prefill.text)
                self.assertEqual(c.get("/b2b/rfq",params={"products":"x"*3001}).status_code,400)
                self.assertEqual(c.get("/admin/b2b").status_code,401)
                data=dict(company="Test company",email="test@example.com",products="GPPS 100 MT",destination="Mersin",terms="CIF")
                self.assertEqual(c.post("/b2b/rfq",data=dict(data,csrf_token="bad")).status_code,403)
                key=csrf("/b2b/rfq")
                self.assertEqual(c.post("/b2b/rfq",data=dict(data,csrf_token=key,terms="INVALID")).status_code,400)
                response=c.post("/b2b/rfq",data=dict(data,csrf_token=key))
                self.assertEqual(response.status_code,200)
                token=re.search(r"<p>([A-Za-z0-9_-]{43})</p>",response.text).group(1)
                self.assertIn("received",c.post("/b2b/track",data=dict(token=token,csrf_token=csrf("/b2b/track"))).text)
                self.assertEqual(c.post("/b2b/track",data=dict(token="wrong",csrf_token=key)).status_code,404)
                c.post("/admin/login",data=dict(username="testadmin",password="test-only-password-123",csrf_token=key))
                inbox=c.get("/admin/b2b")
                self.assertEqual(inbox.status_code,200)
                self.assertIn("Test company",inbox.text)
                import hashlib
                c.post("/admin/b2b",data=dict(key=hashlib.sha256(token.encode()).hexdigest(),status="quoted",csrf_token=csrf("/admin/b2b")))
                self.assertIn("quoted",c.post("/b2b/track",data=dict(token=token,csrf_token=csrf("/b2b/track"))).text)
                c.cookies.clear()
                self.assertEqual(c.get("/b2b/account",follow_redirects=False).status_code,303)
                for email in ("first@example.com","second@example.com"):
                    self.assertEqual(c.post("/b2b/register",data=dict(email=email,company="Customer",password="customer-test-123",csrf_token=csrf("/b2b/register")),follow_redirects=False).status_code,303)
                self.assertEqual(c.post("/b2b/login",data=dict(email="first@example.com",password="wrong",csrf_token=csrf("/b2b/login"))).status_code,401)
                c.post("/b2b/login",data=dict(email="first@example.com",password="customer-test-123",csrf_token=csrf("/b2b/login")))
                c.post("/b2b/rfq",data=dict(data,products="PRIVATE-FIRST-QUOTE",csrf_token=csrf("/b2b/rfq")))
                self.assertIn("PRIVATE-FIRST-QUOTE",c.get("/b2b/account").text)
                self.assertEqual(c.get("/admin/b2b").status_code,401)
                c.post("/b2b/logout",data=dict(csrf_token=csrf("/b2b/account")))
                c.post("/b2b/login",data=dict(email="second@example.com",password="customer-test-123",csrf_token=csrf("/b2b/login")))
                self.assertNotIn("PRIVATE-FIRST-QUOTE",c.get("/b2b/account").text)
if __name__=="__main__": unittest.main()
