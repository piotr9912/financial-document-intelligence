import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from reportlab.pdfgen.canvas import Canvas

from app import storage
from app.extract import extract, fields
from app.generate import validate
from app.main import app
from app.search import retrieve


def pdf(*pages):
    out = io.BytesIO()
    c = Canvas(out)
    for line in pages:
        c.drawString(40, 650, line)
        c.showPage()
    c.save()
    return out.getvalue()


class Workspace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        env = patch.dict(
            os.environ, {"VAULT_DB": tmp.name + "/test.db", "OPENAI_API_KEY": ""}
        )
        env.start()
        cls.addClassCleanup(env.stop)
        cls.client = cls.enterClassContext(
            TestClient(app, base_url="http://127.0.0.1:8004")
        )

    def upload(self, data, name="example.pdf"):
        return self.client.post(
            "/api/documents",
            params={"name": name},
            headers={"Content-Type": "application/pdf"},
            content=data,
        )

    def ask(self, q, consent=False):
        return self.client.post(
            "/api/search", json={"query": q, "cloud_consent": consent}
        ).json()

    def test_scan(self):
        pages = self.client.get("/api/documents").json()["pages"]
        scan = next(p for p in pages if p["name"] == "trade-scan.pdf")
        self.assertEqual(scan["source"], "OCR")
        page = self.client.get("/api/pages/" + str(scan["id"])).json()
        values = {x["label"]: x["value"] for x in page["fields"]}
        self.assertEqual(values["Settlement date"], "2026-12-03")
        self.assertEqual(values["Exchange rate"], "1.0800")
        self.assertEqual(values["Buy amount"], "USD 54000.00")

    def test_preview(self):
        r = self.client.get("/api/pages/1/image")
        self.assertTrue(r.content.startswith(b"\x89PNG"))

    def test_missing_page(self):
        self.assertEqual(self.client.get("/api/pages/999").status_code, 404)

    def test_fixture_duplicate(self):
        self.assertFalse(
            self.upload((storage.ROOT / "samples/invoice.pdf").read_bytes()).json()[
                "added"
            ]
        )

    def test_upload_and_persistence(self):
        data = pdf(
            "Another document, ID REF-7900",
            "Contract number ABC-9201 for new workspace",
        )
        self.assertTrue(self.upload(data).json()["added"])
        self.assertFalse(self.upload(data, "same.pdf").json()["added"])
        storage.init()
        self.assertEqual(self.ask("ABC-9201")["hits"][0]["number"], 2)

    def test_atomic(self):
        data = pdf("First page for reference TX-00092", "")
        self.assertEqual(self.upload(data).status_code, 400)
        self.assertEqual(self.ask("TX-00092")["hits"], [])

    def test_invalid_upload(self):
        self.assertEqual(self.upload(b"fake").status_code, 400)
        self.assertEqual(self.upload(b"%PDF-corrupt").status_code, 400)
        self.assertEqual(self.upload(b"fake", "../name.pdf").status_code, 400)

    def test_page_limit(self):
        with self.assertRaises(ValueError):
            extract(pdf(*["synthetic document text"] * 13))

    def test_size(self):
        self.assertEqual(self.upload(b"x" * 5000001).status_code, 413)

    def test_fields(self):
        self.assertEqual(fields("Due date: 2026-01-03")[0]["value"], "2026-01-03")
        self.assertEqual(fields("No known labels"), [])

    def test_origin(self):
        self.assertEqual(
            self.client.get("/", headers={"Origin": "http://unknown"}).status_code, 403
        )

    def test_consent_type(self):
        self.assertEqual(
            self.client.post(
                "/api/search", json={"query": "invoice", "cloud_consent": "yes"}
            ).status_code,
            422,
        )

    def test_reference(self):
        self.assertEqual(
            {(p["name"], p["number"]) for p in self.ask("INV-2048")["hits"]},
            {("invoice.pdf", 1), ("statement.pdf", 2)},
        )

    def test_ranked_evidence(self):
        cases = [
            ("What is the closing balance?", "statement.pdf", 1, "79500.00"),
            ("Jakie było saldo końcowe?", "statement.pdf", 1, "79500.00"),
            ("Opening balance", "statement.pdf", 1, "92000.00"),
            ("Payment reference", "statement.pdf", 2, "INV-2048"),
            ("Beneficiary", "statement.pdf", 2, "Northwind"),
            ("Payment status", "statement.pdf", 2, "Booked"),
            ("Termin płatności faktury", "invoice.pdf", 1, "2026-12-02"),
            ("Due date", "invoice.pdf", 1, "2026-12-02"),
            ("Jaka jest kwota faktury?", "invoice.pdf", 1, "12500.00"),
            ("Invoice number", "invoice.pdf", 1, "INV-2048"),
            ("Supplier", "invoice.pdf", 1, "Northwind"),
            ("Settlement date", "trade-scan.pdf", 1, "2026-12-03"),
            ("Buy amount", "trade-scan.pdf", 1, "54000.00"),
            ("Kurs wymiany", "trade-scan.pdf", 1, "1.0800"),
            ("Counterparty", "trade-scan.pdf", 1, "Summit Markets"),
        ]
        with storage.session() as db:
            for q, name, n, quote in cases:
                with self.subTest(query=q):
                    h = retrieve(db, q)[0]
                    self.assertEqual((h["name"], h["number"]), (name, n))
                    self.assertIn(quote, h["quote"])
                    self.assertIn(h["quote"], h["body"])

    @patch("app.main.generate")
    def test_offline(self, mock):
        self.ask("invoice")
        for q in [
            "How to bake pizza?",
            "What is the mortgage interest rate?",
            "Invoice INV-9999",
        ]:
            self.assertFalse(self.ask(q, True)["hits"])
        mock.assert_not_called()

    def test_no_key(self):
        r = self.ask("supplier", True)
        self.assertIsNone(r["draft"])
        self.assertTrue(r["hits"])

    def test_evidence_guard(self):
        source = [{"id": 1, "body": "Invoice number INV-2048"}]
        fact = {
            "page_id": 1,
            "label": "ID",
            "value": "INV-2048",
            "quote": "Invoice number INV-2048",
        }
        for update in (
            {"page_id": 3},
            {"quote": "Invented INV-2048"},
            {"value": "INV-9999"},
            {"page_id": True},
        ):
            self.assertIsNone(
                validate(
                    {
                        "supported": True,
                        "answer": "test",
                        "facts": [dict(fact, **update)],
                    },
                    source,
                )
            )

    @patch.dict(os.environ, {"OPENAI_API_KEY": "fake", "OPENAI_MODEL": "test"})
    @patch("app.generate.httpx.post")
    def test_model(self, post):
        fact = {
            "page_id": 1,
            "label": "Supplier",
            "value": "Northwind Analytics",
            "quote": "Supplier Northwind Analytics",
        }
        response = {"answer": "Northwind Analytics", "supported": True, "facts": [fact]}
        post.return_value = httpx.Response(
            200,
            request=httpx.Request("POST", "https://example.org"),
            json={
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {"type": "output_text", "text": json.dumps(response)}
                        ],
                    }
                ],
            },
        )
        self.assertEqual(self.ask("Supplier", True)["draft"]["facts"], [fact])
        self.assertFalse(post.call_args.kwargs["json"]["store"])
        post.side_effect = httpx.TimeoutException("timeout")
        self.assertIsNone(self.ask("supplier", True)["draft"])
