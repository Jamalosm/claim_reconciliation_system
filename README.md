# Claim Reconciliation Automation

## 1. Project Overview

Claim Reconciliation Automation is a FastAPI-based service that accepts two PDF documents:

1. An approval letter PDF
2. A settlement/payment advice PDF

The application extracts text from both PDFs, validates that the documents are the expected types, extracts structured claim and payment fields, and reconciles the approval amount against the settlement amount.

The processing is asynchronous. The upload API creates a Celery task and immediately returns a `task_id`. The client can then poll the task-status endpoint to retrieve the final reconciliation result.

The main output contains:

* Claim/bill information
* Settlement status
* Variance
* Net amount received
* TDS
* UTR information
* Approval-vs-advice comparisons
* Difference attribution
* Human-readable settlement remarks

The main orchestration is handled by `ComparisonService`, which coordinates `PDFReader`, `DocumentClassifier`, `ApprovalParser`, `SettlementParser`, and `ReconciliationService`.

---

## 2. Problem Statement

The assignment addresses reconciliation between an approval document and a settlement/payment advice document.

The implementation automates the flow of:

* Reading both PDF documents
* Identifying whether each PDF is the expected document type
* Extracting claim, bill, amount, deduction, and payment-reference fields
* Comparing the approved amount with the settlement information
* Calculating the settlement variance
* Identifying supported deduction categories responsible for the variance
* Producing a final structured result

The implementation is focused specifically on the document-processing and reconciliation workflow described above. Additional business processes outside this workflow are **not specified in the current implementation**.

---

## 3. Solution Overview

The implemented solution follows this sequence:

```text
Approval PDF + Settlement PDF
            |
            v
       FastAPI Upload
            |
            v
     Temporary PDF Files
            |
            v
      Celery Task Queue
            |
            v
    compare_claim_task()
            |
            v
     ComparisonService
            |
            +----------------------+
            |                      |
            v                      v
       PDFReader              PDFReader
            |                      |
            v                      v
    approval_text           settlement_text
            |                      |
            +----------+-----------+
                       |
                       v
              DocumentClassifier
                       |
                       v
              Document Validation
                       |
             +---------+---------+
             |                   |
             v                   v
      ApprovalParser      SettlementParser
             |                   |
             v                   v
      ApprovalModel       SettlementModel
             |                   |
             +---------+---------+
                       |
                       v
             ReconciliationService
                       |
             +---------+----------+
             |         |          |
             v         v          v
          Variance  Differences  Remarks
                       |
                       v
                 ResponseModel
                       |
                       v
              Celery JSON Result
                       |
                       v
             Task Status API
```

The Celery task calls `ComparisonService().execute_from_paths(...)` and returns `response.model_dump(mode="json")`.

---

## 4. End-to-End Workflow

### Step 1 — PDF Upload

**File:** `app/api/v1/compare.py`

**Function:** `compare_claim()`

The endpoint accepts:

```python
approval_pdf: UploadFile
settlement_pdf: UploadFile
```

Both files are saved as temporary PDF files using `_save_upload_file()`.

---

### Step 2 — File Saving

**Function:** `_save_upload_file()`

The uploaded file is copied into `settings.UPLOAD_DIR` using `tempfile.NamedTemporaryFile`.

The returned values are:

```text
approval_path
settlement_path
```

---

### Step 3 — Celery Task Submission

Still inside `compare_claim()`:

```python
task = compare_claim_task.delay(
    approval_path,
    settlement_path,
    approval_pdf.filename,
    settlement_pdf.filename,
)
```

`.delay()` submits the task instead of executing the reconciliation directly in the request handler. The API returns the Celery `task.id`.

---

### Step 4 — Celery Worker

**File:** `app/tasks.py`

**Task:** `compare_claim_task`

The task calls:

```python
ComparisonService().execute_from_paths(
    approval_path=approval_path,
    settlement_path=settlement_path,
    approval_url=approval_url,
    payment_url=payment_url,
    cleanup=True,
)
```

It then converts the returned `ResponseModel` to JSON-compatible data using:

```python
response.model_dump(mode="json")
```

---

### Step 5 — `ComparisonService`

**File:** `app/services/comparison_service.py`

**Class:** `ComparisonService`

The constructor creates:

```text
PDFReader
ApprovalParser
SettlementParser
ReconciliationService
DocumentClassifier
```

`execute_from_paths()` is the main coordinator for the complete comparison workflow.

---

### Step 6 — PDF Text Extraction

**Class:** `PDFReader`

**Function:** `extract_text()`

For each PDF:

```text
PDF path
   ↓
NativePDFReader
   ↓
TextNormalizer
   ↓
ConfidenceEngine
   ↓
good text → return
bad text  → OCRReader → normalize → return
```

---

### Step 7 — Document Classification

**Class:** `DocumentClassifier`

The extracted approval and settlement texts are classified separately.

```text
approval_text
     ↓
DocumentClassifier.classify()

settlement_text
     ↓
DocumentClassifier.classify()
```

`ComparisonService._validate_document_types()` then verifies the expected document types.

---

### Step 8 — Approval Parsing

**Class:** `ApprovalParser`

```text
approval_text
     ↓
FieldExtractor.extract_many()
     ↓
ApprovalModel
```

Required approval fields are:

```text
claim_no
total_amount_authorised
```

---

### Step 9 — Settlement Parsing

**Class:** `SettlementParser`

```text
settlement_text
     ↓
FieldExtractor.extract_many()
     ↓
SettlementTableExtractor fallback for bill number
     ↓
SettlementModel
```

The required settlement amount is:

```text
net_amount_received
```

---

### Step 10 — Reconciliation

**Class:** `ReconciliationService`

The service receives:

```text
ApprovalModel
SettlementModel
```

and calculates:

* Variance
* `fully_settled`
* Difference attribution
* Approval-vs-advice comparisons
* Remarks
* Final `ResponseModel`

---

### Step 11 — Final Response

`ReconciliationService.compare()` returns `ResponseModel`.

The response contains:

```text
status
bill_no
approval_url
payment_url
fully_settled
variance
paid_remarks
net_amount
tds_amount
utr_no
utr_date
new_comparisons
differences
```

---

### Step 12 — Task Status API

The client uses the returned `task_id` with:

```text
GET /compare/{task_id}
```

The endpoint checks `AsyncResult` and returns the current Celery state.

---

## 5. System Architecture

```mermaid
flowchart TD
    Client --> FastAPI

    FastAPI --> CompareRouter["app/api/v1/compare.py"]
    CompareRouter --> SaveFiles["_save_upload_file()"]
    CompareRouter --> Celery["compare_claim_task.delay()"]

    Celery --> Worker["Celery Worker"]
    Worker --> Task["compare_claim_task()"]

    Task --> ComparisonService["ComparisonService.execute_from_paths()"]

    ComparisonService --> PDFReader["PDFReader.extract_text()"]

    PDFReader --> NativeReader["NativePDFReader"]
    PDFReader --> Normalizer["TextNormalizer"]
    PDFReader --> Confidence["ConfidenceEngine"]
    PDFReader --> OCR["OCRReader"]

    ComparisonService --> Classifier["DocumentClassifier.classify()"]

    Classifier --> ApprovalParser["ApprovalParser.parse()"]
    Classifier --> SettlementParser["SettlementParser.parse()"]

    ApprovalParser --> FieldExtractor["FieldExtractor"]
    SettlementParser --> FieldExtractor

    FieldExtractor --> Confidence

    SettlementParser --> TableExtractor["SettlementTableExtractor"]

    ApprovalParser --> ApprovalModel["ApprovalModel"]
    SettlementParser --> SettlementModel["SettlementModel"]

    ApprovalModel --> Reconciliation["ReconciliationService.compare()"]
    SettlementModel --> Reconciliation

    Reconciliation --> Remarks["RemarksService.generate()"]
    Reconciliation --> Response["ResponseModel"]

    Response --> CeleryResult["Celery Result"]
    CeleryResult --> StatusAPI["GET /compare/{task_id}"]
    StatusAPI --> Client
```

## The component relationships above are based on the imports and direct calls in the attached implementation.

## 6. Component Responsibilities

| Component                  | Responsibility                                                                                                                                                                    |
| -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `app/main.py`              | Creates the FastAPI application, registers exception handlers, and includes the health and comparison routers.                                                                    |
| `app/api/v1/compare.py`    | Accepts the two PDF uploads, saves them, submits the Celery task, and exposes task-status polling.                                                                                |
| `app/api/v1/health.py`     | Provides the health endpoint. Exact response fields are not specified in the reviewed code extract; the existing project README describes API, Redis, Celery, and version status. |
| `app/tasks.py`             | Defines `compare_claim_task`, which invokes `ComparisonService`.                                                                                                                  |
| `ComparisonService`        | Coordinates PDF extraction, document validation, parsing, reconciliation, and temporary-file cleanup.                                                                             |
| `PDFReader`                | Orchestrates native extraction, normalization, PDF text-quality checking, and OCR fallback.                                                                                       |
| `NativePDFReader`          | Extracts text from PDF pages using `pypdf`.                                                                                                                                       |
| `OCRReader`                | Converts PDF pages to images and uses `pytesseract` to extract text.                                                                                                              |
| `TextNormalizer`           | Normalizes Unicode, line endings, currency, punctuation, OCR artifacts, labels, spaces, and line breaks.                                                                          |
| `DocumentClassifier`       | Classifies normalized text as `Approval`, `Settlement`, or `Unknown` using keyword scores.                                                                                        |
| `ApprovalParser`           | Extracts approval fields and creates `ApprovalModel`.                                                                                                                             |
| `SettlementParser`         | Extracts settlement fields, applies bill-number table fallback, and creates `SettlementModel`.                                                                                    |
| `FieldExtractor`           | Executes field patterns, cleans values, validates them, scores confidence, and selects the best valid result.                                                                     |
| `SettlementTableExtractor` | Extracts settlement bill numbers from table-style text when the normal bill-number patterns do not find one.                                                                      |
| `ConfidenceEngine`         | Checks PDF text quality and calculates field-level confidence scores.                                                                                                             |
| `ReconciliationService`    | Calculates variance, settlement status, differences, comparisons, remarks, and the final response.                                                                                |
| `RemarksService`           | Converts difference information into human-readable settlement remarks.                                                                                                           |
| Pydantic models            | Represent structured approval, settlement, and final response data.                                                                                                               |
| Exception handling         | Provides `PDFReadException`, `ValidationException`, and parser-level `ExtractionException` handling paths.                                                                        |

`main.py` registers the comparison and health routers and the `PDFReadException` and `ValidationException` handlers.

---

## 7. PDF Processing Flow

### Native PDF extraction

`NativePDFReader` uses:

```python
from pypdf import PdfReader
```

It loops through all PDF pages and calls:

```python
page.extract_text()
```

The extracted page text is joined together.

### Text normalization

`TextNormalizer.normalize()` applies multiple normalization operations, including:

* Unicode normalization
* Line-ending normalization
* Currency normalization
* Punctuation normalization
* OCR garbage removal
* Broken-line handling
* Label normalization
* Space collapsing
* Duplicate empty-line removal

For example, the implementation normalizes labels such as `Claim Number` to `Claim No` and `Net Amount Received` to `Net Amount`.

### PDF confidence check

`ConfidenceEngine.is_text_quality_good()`:

1. Rejects empty text.
2. Checks configured `PDF_REQUIRED_FIELDS`.
3. Counts matched required keywords.
4. Compares the score against `PDF_CONFIDENCE_THRESHOLD`.

### OCR fallback

If normalized native text does not meet the PDF confidence threshold:

```text
Native extraction
      ↓
Low confidence
      ↓
OCRReader
      ↓
pdf2image.convert_from_path()
      ↓
pytesseract.image_to_string()
      ↓
TextNormalizer
```

`OCRReader` uses the configured `settings.TESSERACT_CMD`.

If OCR also produces empty text, `PDFReadException` is raised.

---

## 8. Document Classification

**Class:** `DocumentClassifier`

The classifier has three possible values:

```python
APPROVAL = "Approval"
SETTLEMENT = "Settlement"
UNKNOWN = "Unknown"
```

### Approval keywords

```text
Approval Letter
Pre Authorization
Authorized Amount
Approval
Approved
Sanctioned Amount
Claim Approved
```

### Settlement keywords

```text
Settlement Advice
Cheque Amount
NEFT
UTR
Transaction Date
TDS
Settlement
Amount Paid
```

### Scoring

`_score()` lowercases the text and counts how many keywords occur in it.

```text
approval_score   = number of approval keyword matches
settlement_score = number of settlement keyword matches
```

If:

```text
approval_score > settlement_score
AND
approval_score > 0
```

the document is classified as `Approval`.

If:

```text
settlement_score > approval_score
AND
settlement_score > 0
```

it is classified as `Settlement`.

Otherwise it remains `Unknown`.

Therefore, a tie results in `Unknown`, and a document with zero matches also results in `Unknown`.

`ComparisonService` then requires:

```text
approval PDF → Approval
settlement PDF → Settlement
```

Otherwise it raises `ValidationException`.

---

## 9. Field Extraction

### `FieldPattern`

Each extraction pattern is represented by:

```python
@dataclass(frozen=True)
class FieldPattern:
    name: str
    regex: str
    confidence: float = 90.0
    cleaner: ValueCleaner | None = None
    validator: ValueValidator | None = None
    alias: str | None = None
```

So a field pattern can define:

* Field/pattern name
* Regular expression
* Base confidence
* Cleaner function
* Validator function
* Human-readable alias

### Multiple patterns

A field can have multiple patterns.

For example, amount patterns are generated from multiple possible labels:

```text
Discount
Hospital Discount
Early Payment Discount
...
```

The `amount_patterns()` helper creates a `FieldPattern` for each label.

### Multiple matches

`FieldExtractor.extract()`:

1. Tries every pattern.
2. Tries every occurrence of each pattern.
3. Extracts `match.group(1)`.
4. Cleans the value.
5. Calculates confidence.
6. Validates the value.
7. Rejects invalid or low-confidence results.
8. Keeps the highest-confidence valid result.

### Confidence calculation

`ConfidenceEngine.score_pattern()` starts from the pattern's base confidence.

The current implementation:

* Subtracts `25` when the value length is `<= 2`
* Adds `5` when the value contains an alphanumeric character
* Subtracts `15` when the value is purely alphabetic
* Clamps the final value between `0` and `100`

### Rejected results

Invalid and low-confidence results are retained as `best_rejected_result` so that extraction metadata can still be returned if no valid result exists.

A successful extraction returns an `ExtractionResult` containing:

```text
field_name
value
confidence
matched_alias
matched_pattern
```

---

## 10. Approval Parsing

**File:** `app/parsers/approval_parser.py`

**Class:** `ApprovalParser`

### Required fields

```text
claim_no
total_amount_authorised
```

### Amount fields

```text
total_amount_authorised
discount
copay
addl_non_medical
rrr_proportionate_charges
doctor_fee
tariff_difference
monitoring_charges
general_credit
short_reports
sum_insured_exhausted
```

### Flow

```text
ApprovalParser.parse()
        ↓
FieldExtractor.extract_many()
        ↓
APPROVAL_FIELD_PATTERNS
        ↓
ApprovalModel
        ↓
_missing_required_fields()
        ↓
return ApprovalModel
```

The parser populates numeric fields with `0` when the extracted value is falsy.

If `claim_no` is missing or `total_amount_authorised == 0`, `ExtractionException` is raised.

---

## 11. Settlement Parsing

**File:** `app/parsers/settlement_parser.py`

**Class:** `SettlementParser`

The settlement parser uses:

```python
SETTLEMENT_FIELD_PATTERNS
```

and requires:

```text
net_amount_received
```

### Settlement fields

The implementation extracts fields including:

```text
claim_no
bill_no
net_amount_received
tds
discount
copay
addl_non_medical
rrr_proportionate_charges
doctor_fee
tariff_difference
monitoring_charges
general_credit
short_reports
sum_insured_exhausted
utr_no
utr_date
```

### Bill number fallback

If normal field extraction does not find `bill_no`:

```python
bill_no = SettlementTableExtractor.extract_bill_no(text)
```

`SettlementTableExtractor` supports multiline and single-line settlement-table layouts.

### Required-field validation

Settlement parsing fails when:

```text
bill_no is missing
AND
claim_no is missing
```

or:

```text
net_amount_received == 0
```

In either case, `ExtractionException` is raised.

---

## 12. Reconciliation Logic

**Class:** `ReconciliationService`

### Variance

The implemented formula is:

```text
variance =
    total_amount_authorised
    - (net_amount_received + tds)
```

For example:

```text
Authorised Amount = ₹50,000
Net Amount        = ₹48,000
TDS               = ₹2,000

variance = 50,000 - (48,000 + 2,000)
         = 0
```

### Fully settled tolerance

The implementation considers a claim fully settled when:

```python
-10 <= variance <= 10
```

So a variance of `0`, `5`, or `-8` is considered fully settled.

### Difference attribution

The supported deduction fields are processed in this order:

```text
discount
copay
addl_non_medical
rrr_proportionate_charges
doctor_fee
tariff_difference
general_credit
monitoring_charges
short_reports
sum_insured_exhausted
```

The implementation starts with the total positive variance as `remaining`.

For every deduction field:

```text
attributed_value = min(remaining, extracted_value)
remaining -= attributed_value
```

Any balance left after all supported deduction fields is stored as:

```text
others
```

This prevents the attributed deduction amounts from exceeding the total variance.

### Approval vs advice comparisons

`_build_new_comparisons()` creates side-by-side values such as:

```text
approval_copay
advice_copay

approval_discount
advice_discount

approval_addl_non_medical
advice_addl_non_medical

...
```

The `advice_` prefix represents values from `SettlementModel`.

### Remarks

`RemarksService.generate()` converts the difference information into readable text.

Examples include:

```text
Claim fully settled.
```

or:

```text
Settlement variance is due to Discount.
```

or:

```text
Settlement variance is partially explained by Discount and Copayment;
balance difference of Rs 1000 could not be attributed to any identified
deduction category.
```

---

## 13. Asynchronous Processing

The asynchronous workflow is implemented using Celery.

### Submission

The FastAPI endpoint calls:

```python
compare_claim_task.delay(...)
```

and immediately returns:

```text
task_id
```

### Worker task

The Celery task is:

```python
@celery_app.task(name="compare_claim_task")
def compare_claim_task(...):
```

It executes:

```python
ComparisonService().execute_from_paths(...)
```

and returns:

```python
response.model_dump(mode="json")
```

### Task states

The polling API handles:

| Celery state | API status   |
| ------------ | ------------ |
| `PENDING`    | `Pending`    |
| `STARTED`    | `Processing` |
| `SUCCESS`    | `Completed`  |
| `FAILURE`    | `Failed`     |

For `SUCCESS`, the final result is returned under `result`. For `FAILURE`, the exception/result is returned as an error string.

---

## 14. API Documentation

### `GET /`

Returns the API's root response.

The exact response body is defined by the current `health.py`/root implementation; **not specified in the reviewed code extract**.

---

### `GET /health`

Health/status endpoint.

The existing project README describes this endpoint as exposing API, Redis, Celery, and version status. The exact response schema is **not specified in the reviewed code extract**.

---

### `POST /compare/`

**Purpose:** Upload approval and settlement PDFs and start reconciliation.

**Request:**

Multipart form-data:

```text
approval_pdf   File
settlement_pdf File
```

Both are required.

**Response:**

```json
{
  "status": "submitted",
  "message": "Files uploaded successfully. Claim reconciliation has started.",
  "task_id": "<celery-task-id>",
  "approval_file": "<original filename>",
  "settlement_file": "<original filename>"
}
```

---

### `GET /compare/{task_id}`

**Purpose:** Poll the status and retrieve the reconciliation result.

**Path parameter:**

```text
task_id
```

**Possible responses:**

#### Pending

```json
{
  "task_id": "...",
  "status": "Pending"
}
```

#### Processing

```json
{
  "task_id": "...",
  "status": "Processing"
}
```

#### Completed

```json
{
  "task_id": "...",
  "status": "Completed",
  "result": {}
}
```

#### Failed

```json
{
  "task_id": "...",
  "status": "Failed",
  "error": "..."
}
```

No additional API endpoints are confirmed by the reviewed implementation.

---

## 15. Project Structure

The project contains the following confirmed structure:

```text
claim-reconciliation/
│
├── app/
│   ├── api/
│   │   └── v1/
│   │       ├── compare.py
│   │       └── health.py
│   │
│   ├── core/
│   │   ├── config.py
│   │   ├── exceptions.py
│   │   └── logger.py
│   │
│   ├── extractors/
│   │   ├── confidence_engine.py
│   │   ├── extraction_result.py
│   │   ├── field_extractor.py
│   │   ├── native_reader.py
│   │   ├── ocr_reader.py
│   │   ├── pdf_reader.py
│   │   ├── settlement_table_extractor.py
│   │   ├── text_normalizer.py
│   │   ├── value_parsers.py
│   │   └── patterns/
│   │
│   ├── models/
│   │
│   ├── output/
│   │
│   ├── parsers/
│   │   ├── approval_parser.py
│   │   └── settlement_parser.py
│   │
│   ├── schemas/
│   │
│   ├── services/
│   │   ├── comparison_service.py
│   │   ├── document_classifier.py
│   │   ├── reconciliation_service.py
│   │   └── remarks_service.py
│   │
│   ├── celery_app.py
│   ├── main.py
│   └── tasks.py
│
├── sample_files/
├── tests/
├── tmp_uploads/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

The project directory listing confirms the main application directories and root files above.
The exact individual files inside `models/`, `schemas/`, `utils/`, and `patterns/` are not all visible in the reviewed code extract; therefore additional filenames are **not specified in the current implementation review**.

---

## 16. Error Handling

### `PDFReadException`

Used when:

* A PDF path does not exist
* Native PDF reading fails
* OCR produces no usable text

Examples:

```text
PDF not found
Unable to read PDF
Unable to extract text from PDF
```

### `ValidationException`

Used by `ComparisonService._validate_document_types()` when:

```text
approval PDF != Approval
```

or:

```text
settlement PDF != Settlement
```

### `ExtractionException`

Used by both parsers when required extracted values are missing.

Approval:

```text
claim_no
total_amount_authorised
```

Settlement:

```text
bill_no_or_claim_no
net_amount_received
```

### FastAPI exception handlers

`main.py` registers handlers for:

```text
PDFReadException
ValidationException
```

Celery task failures are surfaced through the `FAILURE` state of the task-status API.

---

## 17. Logging and Observability

The implementation uses a central `logger` throughout the processing pipeline.

Examples include:

### PDF extraction

```text
Native extraction page <n> produced <n> characters
```

### PDF confidence

```text
PDF confidence score : <score>/<total>
Matched fields : [...]
```

### Document classification

```text
Detected Document Type
Approval Score
Settlement Score
```

### Field extraction

```text
Field
Value
Alias
Regex
Confidence
```

### Parsing

Approval and settlement parsers log extracted claim numbers, bill numbers, amounts, TDS/UTR information, and parser summaries.

### Reconciliation

The implementation logs:

```text
Final Response Summary
Processing Time
New Comparisons
Differences
Final Remarks
```

The processing time is measured using `time.perf_counter()`.

---

## 18. Setup and Installation

The project contains:

```text
requirements.txt
.env.example
Dockerfile
docker-compose.yml
```

The existing project instructions use:

```bash
python -m venv .venv
```

Windows activation:

```powershell
.\.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create the environment file:

```powershell
copy .env.example .env
```

### Tesseract

The OCR implementation reads:

```text
settings.TESSERACT_CMD
```

and assigns it to:

```python
pytesseract.pytesseract.tesseract_cmd
```

Therefore a valid Tesseract executable path is required for the OCR fallback.

The existing project README specifically instructs Windows users to set `TESSERACT_CMD` in `.env`.

### Run FastAPI

The existing project instructions use:

```bash
uvicorn app.main:app --reload
```

### Run Celery

The existing project instructions use:

```bash
celery -A app.celery_app.celery_app worker --loglevel=info --pool=solo
```

### Redis

The existing project instructions require Redis to be running for the local Celery/API workflow.

The exact broker/result-backend configuration values are **not specified in the reviewed code extract**.

### Docker

The existing project instructions provide:

```powershell
copy .env.example .env
docker compose up --build
```

The API is documented there as running on:

```text
http://localhost:8000
```

---

## 19. Example Flow

Consider:

```text
Approval:
Authorized Amount = ₹50,000

Settlement:
Net Amount Received = ₹48,000
TDS = ₹2,000
```

The implemented formula is:

```text
variance =
    authorised amount
    - (net amount received + TDS)
```

Therefore:

```text
variance = 50,000 - (48,000 + 2,000)
         = 50,000 - 50,000
         = 0
```

The implementation checks:

```python
-10 <= variance <= 10
```

Since:

```text
0 is between -10 and +10
```

the result is:

```text
fully_settled = True
```

`RemarksService.generate()` then returns:

```text
Claim fully settled.
```

---

## 20. Design Decisions

The following are design rationale inferred from the implementation.

### Separate PDF extraction

`PDFReader` coordinates native extraction, normalization, confidence checking, and OCR fallback.

This keeps PDF-to-text processing separate from business-level parsing.

### Separate classification

`DocumentClassifier` answers:

```text
"What type of document is this?"
```

before the specialized parsers are called.

This prevents the approval and settlement parsers from processing a document that was classified as the wrong type.

### Separate parsers

`ApprovalParser` and `SettlementParser` convert normalized text into their respective models.

This keeps document-specific field definitions separate.

### Generic `FieldExtractor`

Both parsers reuse `FieldExtractor` rather than implementing their own regex execution loop.

The extractor supports:

```text
patterns
cleaners
validators
confidence
aliases
multiple matches
```

This provides a common extraction mechanism for both document types.

### Separate confidence engine

`ConfidenceEngine` handles both PDF-level text quality and field-level extraction confidence.

### Separate reconciliation service

`ReconciliationService` receives structured models rather than raw PDF text.

Its responsibility is therefore focused on reconciliation calculations rather than PDF processing.

---

## 21. Limitations

The following limitations are observable from the implementation.

### Keyword-based document classification

`DocumentClassifier` uses keyword occurrence counts rather than a trained document-classification model.

A tie or zero keyword matches results in `Unknown`.

### Regex/pattern-based extraction

Field extraction depends on configured `FieldPattern` regular expressions and their aliases.

Documents with significantly different layouts may require additional patterns.

### OCR dependency

OCR fallback depends on:

```text
pdf2image
pytesseract
Tesseract
```

and the configured Tesseract executable.

### Local temporary files

Uploaded PDFs are stored as temporary files on the application filesystem and later cleaned up by `ComparisonService` when `cleanup=True`.

### Task polling

The current client-facing workflow uses polling through:

```text
GET /compare/{task_id}
```

A push-based completion mechanism is **not specified in the current implementation**.

### Database persistence

No application database persistence is present in the reviewed implementation.

### Authentication and authorization

Authentication and authorization are **not specified in the current implementation**.

### ML-based extraction

Machine-learning-based document classification or field extraction is **not implemented in the current implementation**.

---

## 22. Future Improvements

**NOT CURRENTLY IMPLEMENTED**

The following are possible future improvements:

* Stronger document classification beyond keyword scoring
* More robust OCR preprocessing and OCR error handling
* Additional document-layout patterns
* Database persistence for reconciliation history
* Object storage instead of local temporary-file storage
* Authentication and authorization
* Automated API and integration test coverage
* More detailed monitoring and metrics
* Better task-result lifecycle management
* Additional reconciliation rules and configurable business rules
* Structured audit history for extracted values and reconciliation decisions

These are suggestions only and should not be considered existing project functionality.

---

## 23. Interview Discussion Points

### 1. Why is Celery used?

## The API submits `compare_claim_task` using `.delay()` and returns a `task_id` instead of performing the complete PDF processing synchronously. The task later executes `ComparisonService.execute_from_paths()`.

### 2. What is the responsibility of `ComparisonService`?

`ComparisonService` acts as the coordinator. It creates the reader, parsers, classifier, and reconciliation service, then executes the complete workflow from PDF text extraction through final reconciliation.

---

### 3. How does OCR fallback work?

`PDFReader` first uses `NativePDFReader`, normalizes the result, and checks it using `ConfidenceEngine.is_text_quality_good()`.

If the text quality is insufficient, it calls `OCRReader`, normalizes the OCR result, and returns it.

---

### 4. How does document classification work?

`DocumentClassifier` counts matching approval and settlement keywords.

The higher non-zero score determines the document type. Equal scores or zero scores produce `Unknown`.

---

### 5. What happens if the wrong PDF is uploaded?

After extraction, `ComparisonService._validate_document_types()` checks both classifications.

For example, if the approval PDF is classified as `Settlement`, it raises:

```text
approval_pdf is not an Approval Letter.
```

---

### 6. Why separate `ApprovalParser` and `SettlementParser`?

They process different document structures and use different pattern maps:

```text
APPROVAL_FIELD_PATTERNS
SETTLEMENT_FIELD_PATTERNS
```

They also create different Pydantic models.

---

### 7. Why have a generic `FieldExtractor`?

Both parsers need the same extraction mechanics:

```text
regex
→ clean
→ validate
→ confidence
→ best result
```

`FieldExtractor` centralizes that behavior instead of duplicating it in each parser.

---

### 8. How is field confidence calculated?

The base confidence comes from the `FieldPattern`.

`ConfidenceEngine.score_pattern()` then adjusts it based on the extracted value's length and character content, and clamps the final score between `0` and `100`.

---

### 9. What happens if multiple regex patterns match?

`FieldExtractor` evaluates all configured patterns and all occurrences. Valid candidates are compared by confidence, and the highest-confidence valid result is selected.

---

### 10. How are missing approval fields handled?

`ApprovalParser` requires:

```text
claim_no
total_amount_authorised
```

If `claim_no` is missing or `total_amount_authorised == 0`, it raises `ExtractionException`.

---

### 11. How is the settlement bill number handled?

The parser first uses normal field extraction.

If `bill_no` is not found, it calls:

```python
SettlementTableExtractor.extract_bill_no(text)
```

which supports settlement-table layouts.

---

### 12. How is variance calculated?

The implementation uses:

```text
variance =
authorised amount
- (net amount received + TDS)
```

This is the primary amount reconciliation calculation.

---

### 13. Why is ₹10 treated as fully settled?

The implementation explicitly defines:

```python
-10 <= variance <= 10
```

as `fully_settled=True`.

The exact business reason for choosing `10` is **not specified in the current implementation**.

---

### 14. How are differences attributed?

For a positive variance, the implementation checks supported deduction fields sequentially and allocates:

```python
min(remaining, extracted_value)
```

Any amount left after all supported fields becomes `others`.

---

### 15. How does task polling work?

The client receives a `task_id` from `POST /compare/`.

It then calls:

```text
GET /compare/{task_id}
```

The endpoint creates an `AsyncResult` and returns the appropriate state:

```text
PENDING
STARTED
SUCCESS
FAILURE
```

---

## Final Execution Chain

For interview discussion, the most useful call chain to remember is:

```text
POST /compare/
    ↓
app/api/v1/compare.py
    ↓
compare_claim()
    ↓
_save_upload_file()
    ↓
compare_claim_task.delay()
    ↓
Celery Worker
    ↓
app/tasks.py
    ↓
compare_claim_task()
    ↓
ComparisonService.execute_from_paths()
    ↓
PDFReader.extract_text()
    ↓
NativePDFReader / TextNormalizer / ConfidenceEngine / OCRReader
    ↓
ComparisonService._validate_document_types()
    ↓
DocumentClassifier.classify()
    ↓
ApprovalParser.parse()
    ↓
FieldExtractor.extract_many()
    ↓
ApprovalModel
    ↓
SettlementParser.parse()
    ↓
FieldExtractor.extract_many()
    ↓
SettlementTableExtractor if bill number fallback is required
    ↓
SettlementModel
    ↓
ReconciliationService.compare()
    ↓
variance
    ↓
_attribute_differences()
    ↓
_build_new_comparisons()
    ↓
RemarksService.generate()
    ↓
ResponseModel
    ↓
response.model_dump(mode="json")
    ↓
Celery Result
    ↓
GET /compare/{task_id}
    ↓
Final JSON
```

This is the implemented execution path from upload to reconciliation result.
