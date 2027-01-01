"""Regression checks for private shipment document PDF formatting."""
import unittest
import re
from datetime import datetime, timezone
from dispatch_documents import pdf_document

class DispatchDocumentTests(unittest.TestCase):
    def setUp(self):
        self.row = (
            "TGG-IRS-2027-TEST", "DOMESTIC", datetime(2027,1,1,10,0,tzinfo=timezone.utc),
            "Örnek Alıcı Ltd. Şti.", "İstanbul", "Erciş, Van", "İstanbul",
            "Çelik profil", "24", "TON", "24000", "20 palet",
            "34 ABC 123", "34 XYZ 456", "Test Sürücü", "Toprak Grup Global",
            "Ürün yüklenmiştir", "ORDER-TEST")

    def test_legacy_pdf_without_extra_details(self):
        data = pdf_document(self.row)
        self.assertTrue(data.startswith(b"%PDF-"))
        self.assertGreater(len(data), 3000)
        self.assertEqual(len(re.findall(rb"/Type\\s*/Page\\b",data)),1)

    def test_pdf_with_tax_dispatch_and_invoice_details(self):
        fields = {"sender_vkn":"1234567890","sender_tax_office":"Erciş",
                  "recipient_vkn":"0987654321","recipient_tax_office":"İstanbul",
                  "dispatch_date":"2027-01-01","dispatch_time":"14:30",
                  "invoice_ref":"FTR-2027-0001"}
        data = pdf_document(self.row, fields)
        self.assertTrue(data.startswith(b"%PDF-"))
        self.assertGreater(len(data), 3000)

    def test_cmr_draft_pdf(self):
        data=pdf_document((self.row[0], "CMR", *self.row[2:]))
        self.assertTrue(data.startswith(b"%PDF-"))

if __name__ == "__main__":
    unittest.main()
