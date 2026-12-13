"""PDFium is process-global and must not be used concurrently."""

import io
import re
import threading
from functools import lru_cache

import pypdfium2 as pdfium

LOCK = threading.Lock()
LIMIT = 5_000_000
LABELS = (
    "Supplier",
    "Customer",
    "Invoice number",
    "Issue date",
    "Due date",
    "Service",
    "Total due",
    "Account holder",
    "Account ID",
    "Statement date",
    "Opening balance",
    "Total debits",
    "Closing balance",
    "Booking date",
    "Payment reference",
    "Beneficiary",
    "Payment amount",
    "Direction",
    "Payment status",
    "Trade ID",
    "Counterparty",
    "Trade date",
    "Settlement date",
    "Buy amount",
    "Sell amount",
    "Exchange rate",
)
PATTERN = re.compile(
    r"^(" + "|".join(LABELS) + r")(?:\s*[:=]\s*|\s+)(.{1,120})$", re.IGNORECASE
)


@lru_cache(maxsize=1)
def engine():
    from rapidocr import RapidOCR

    return RapidOCR(
        params={
            "EngineConfig.onnxruntime.intra_op_num_threads": 2,
            "EngineConfig.onnxruntime.inter_op_num_threads": 1,
        }
    )


def raster(page):
    w, h = page.get_size()
    if not (10 <= min(w, h) and max(w, h) <= 5000):
        raise ValueError("Unsupported page dimensions.")
    return page.render(scale=min(2, 1800 / max(w, h))).to_pil().convert("RGB")


def ocr_read(page):
    result = engine()(raster(page))
    if not result.txts:
        return ""
    # Join neighbouring cells on the same baseline before field parsing.
    words = sorted(
        (float(box[:, 1].mean()), float(box[:, 0].min()), txt)
        for box, txt in zip(result.boxes, result.txts)
    )
    rows = []
    for y, x, txt in words:
        if not rows or y - rows[-1][0] > 10:
            rows.append((y, []))
        rows[-1][1].append((x, txt))
    return "\n".join(" ".join(t for _, t in sorted(row)) for _, row in rows)


def fields(text):
    values = []
    for line in text.splitlines():
        match = PATTERN.fullmatch(line.strip())
        if match:
            values.append({"label": match[1], "value": match[2], "quote": line.strip()})
    return values


def extract(data):
    if not data.startswith(b"%PDF-") or len(data) > LIMIT:
        raise ValueError("Expected a PDF up to 5 MB.")
    with LOCK:
        try:
            with pdfium.PdfDocument(data) as doc:
                if not 1 <= len(doc) <= 12:
                    raise ValueError("Upload 1 to 12 pages.")
                pages = []
                for idx in range(len(doc)):
                    page = doc[idx]
                    text = page.get_textpage().get_text_range().strip()
                    source = "Text"
                    if len(text) < 20:
                        text = ocr_read(page).strip()
                        source = "OCR"
                    if not text or len(text) > 16000:
                        raise ValueError(
                            f"Page {idx + 1} is blank, unreadable or over 16,000 characters."
                        )
                    pages.append(
                        (
                            idx + 1,
                            source,
                            text.replace("\r\n", "\n").replace("\x00", ""),
                        )
                    )
                return pages
        except pdfium.PdfiumError as e:
            raise ValueError(
                "Cannot read this PDF. Check encryption or file integrity."
            ) from e


def preview(data, number):
    with LOCK, pdfium.PdfDocument(data) as doc:
        if not 1 <= number <= len(doc):
            raise ValueError("Unknown page.")
        buf = io.BytesIO()
        raster(doc[number - 1]).save(buf, format="PNG")
        return buf.getvalue()
