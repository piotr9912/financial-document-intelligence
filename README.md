# Folio | Financial Document Intelligence

A middle-office analyst needs to locate the source of a figure across invoices, bank statements and scanned FX confirmations. Folio finds candidate pages, shows the source image next to extracted fields and exports a page-level JSON record. The optional generative step produces a draft with verifiable quotations.

**[Instrukcja po polsku](START_PL.md)** · [Invoice](samples/invoice.pdf) · [Statement](samples/statement.pdf) · [Scanned confirmation](samples/trade-scan.pdf)

## Start locally

On Windows x64, extract the archive and double-click **start_windows.bat**. It uses the Python launcher, creates a virtual environment and installs the OCR dependencies. Wait for Uvicorn, then open http://127.0.0.1:8004. No model key is needed for the default demo.

On Linux x64 with Python 3.12 and SQLite extension loading available, run the following in the project directory.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -v
python -m uvicorn app.main:app --host 127.0.0.1 --port 8004 --no-access-log
```

Alternatively use Docker on x86-64.

```sh
docker build -t folio .
docker run --rm -p 127.0.0.1:8004:8004 -v folio_data:/data folio
```

## Interview walkthrough

| Query | Expected evidence |
| --- | --- |
| INV-2048 | The invoice and page 2 of the bank statement share this reference |
| Closing balance | Page 1 shows EUR 79500.00. Page 2 only mentions the balance |
| Termin płatności faktury | Invoice due date 2026-12-02 |
| Settlement date | Image-only confirmation, 2026-12-03 |
| INV-9999 | No matching evidence |

Compare the beneficiary and debit on statement page 2 with the invoice. The interface lets the analyst review matching information. It never approves or posts a payment. Export the scan as JSON and inspect the page number, SHA-256 document ID, extraction method and exact field quotations.

## Design

1. FastAPI accepts a raw application/pdf body at POST /api/documents?name=example.pdf. SHA-256 prevents repeat imports. A single transaction commits the PDF and all pages. Limits are 40 documents, 5 MB per file, 12 pages and 16,000 characters per page. A blank or unreadable page rejects the batch.
2. PDFium reads embedded text and renders previews. Pages with fewer than 20 text characters go to RapidOCR via ONNX Runtime. OCR cells are grouped by their vertical positions. A fixed English label vocabulary extracts common fields. Mixed text and image layouts, rotation and complex tables can defeat these heuristics.
3. The local encoder maps a small English/Polish financial vocabulary to concepts, hashes terms into 1,024 dimensions and normalizes the vector. These are deterministic feature embeddings with limited synonym support. There is no pretrained language encoder. SQLite stores vectors alongside page records. sqlite-vec computes exact cosine distances by scanning the small corpus. Rebuild the index when changing the encoder.
4. POST /api/search accepts a JSON query string plus optional boolean cloud_consent. Ranking combines vector similarity, concept coverage and field-line matches. Hyphenated numeric identifiers must match. Up to three results include verbatim lines. Scores are ranking heuristics. A related page may still lack the requested answer.
5. GET /api/documents lists pages. GET /api/pages/{id} returns fields and text. Append /image for a PNG preview. User filenames are displayed as text and never used as disk paths.

## Optional retrieval-augmented generation

Set OPENAI_API_KEY and OPENAI_MODEL in the server environment with a Responses API model supporting strict JSON schema. Enter a question, expand Optional AI extraction, check the one-query consent box and click Search pages. The example buttons always use local mode. The cloud request contains the question and full extracted text from up to three pages, plus fixed instructions and page IDs. Charges may apply.

The server checks quoted substrings, value membership and page IDs before displaying an AI draft. A failed request, invalid citation or unsupported answer leaves the local evidence available. A real quotation does not guarantee a correct interpretation. Always review the source.

## Verification and limits

The tests use generated fictional fixtures, real local OCR, 15 hand-written top-result checks, missing evidence cases and simulated provider responses. These regression checks do not measure performance on unseen customer documents. Regenerate fixtures with python samples/generate.py in a clean checkout. For a pilot, label unseen document layouts and measure exact field accuracy, citation correctness and review time separately.

This AI-assisted portfolio demo is single-user. Use trusted synthetic documents only. Local PDFs, extracted text and vectors persist unencrypted in folio.sqlite3 or VAULT_DB. There is no authentication or hardened parser sandbox. Do not expose the service publicly. Live provider access, native Windows startup and Docker require separate verification.
