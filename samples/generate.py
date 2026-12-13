"""Rebuild fictional fixtures with python samples/generate.py."""

from io import BytesIO
from pathlib import Path

import pypdfium2 as pdfium
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).parent
pages = {
    "invoice": [
        (
            "Invoice",
            "INV-2048",
            [
                ("Supplier", "Northwind Analytics"),
                ("Customer", "Cedar Asset Management"),
                ("Invoice number", "INV-2048"),
                ("Issue date", "2026-11-02"),
                ("Due date", "2026-12-02"),
                ("Service", "Portfolio data subscription"),
                ("Total due", "EUR 12500.00"),
            ],
            "Pay within 30 days of issue. Reference INV-2048.",
        )
    ],
    "statement": [
        (
            "Bank statement",
            "ST-4701",
            [
                ("Account holder", "Cedar Asset Management"),
                ("Account ID", "DEMO-0915"),
                ("Statement date", "2026-12-02"),
                ("Opening balance", "EUR 92000.00"),
                ("Total debits", "EUR 12500.00"),
                ("Closing balance", "EUR 79500.00"),
            ],
            "Transaction details appear on page 2.",
        ),
        (
            "Transaction detail",
            "ST-4701",
            [
                ("Booking date", "2026-12-02"),
                ("Payment reference", "INV-2048"),
                ("Beneficiary", "Northwind Analytics"),
                ("Payment amount", "EUR 12500.00"),
                ("Direction", "Debit"),
                ("Payment status", "Booked"),
            ],
            "This entry is included in the closing balance.",
        ),
    ],
    "trade-scan": [
        (
            "Trade confirmation",
            "FX-8051",
            [
                ("Trade ID", "FX-8051"),
                ("Counterparty", "Summit Markets"),
                ("Trade date", "2026-11-30"),
                ("Settlement date", "2026-12-03"),
                ("Buy amount", "USD 54000.00"),
                ("Sell amount", "EUR 50000.00"),
                ("Exchange rate", "1.0800"),
            ],
            "Spot foreign exchange. Synthetic confirmation.",
        )
    ],
}
for key, items in pages.items():
    buf = BytesIO()
    c = Canvas(buf, pagesize=(600, 780), invariant=True)
    for i, (title, ref, rows, note) in enumerate(items, 1):

        def text(x, y, label, size=13, color="#132c45", bold=False, c=c):
            c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
            c.setFillColor(color)
            c.drawString(x, y, label)

        c.setFillColor("#175e61")
        c.rect(42, 723, 16, 16, fill=1, stroke=0)
        text(70, 725, "CEDAR   /   FINANCE OPERATIONS", 12, "#175e61", True)
        text(466, 725, "DEMO ONLY", 12, "#175e61", True)
        text(42, 652, title, 32, bold=True)
        text(44, 616, ref, 16, "#175e61", True)
        for j, (label, value) in enumerate(rows):
            y = 555 - 52 * j
            c.setStrokeColor("#cedadf")
            c.line(42, y + 29, 558, y + 29)
            text(44, y, label, 15)
            text(252, y, value, 16, bold=True)
        c.setFillColor("#eaf3f3")
        c.rect(42, 121, 516, 55, fill=1, stroke=0)
        text(56, 143, note, 13)
        text(42, 50, "Fictional data for demonstration only", 11)
        text(482, 50, f"Page {i} of {len(items)}", 11)
        c.showPage()
    c.save()
    dest = ROOT / (key + ".pdf")
    if key == "trade-scan":
        doc = pdfium.PdfDocument(buf.getvalue())
        image = doc[0].render(scale=2).to_pil()
        scan = Canvas(str(dest), pagesize=(600, 780), invariant=True)
        scan.drawImage(ImageReader(image), 0, 0, 600, 780)
        scan.save()
    else:
        dest.write_bytes(buf.getvalue())
