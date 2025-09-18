# PDF to Structured JSON

Turn any PDF into clean, structured JSON using three complementary techniques: a fast classical parser (PyMuPDF), a layout-aware pipeline (Unstructured), and an LLM-powered extractor (Gemini). Choose the approach that fits your document, constraints, and accuracy needs.

---

## Highlights

- Three parsing strategies in one repo: `PyMuPDF`, `Unstructured`, `LLM (Gemini)`
- Page-ordered content with sections, paragraphs, tables, and charts/images
- Minimal setup, works on Windows PowerShell

---

## Project Structure

- `pdf_processing.py` — PyMuPDF-based parsing with heuristics for headings, tables, and images. Writes `structured_output.json` and saves embedded images to `images/`.
- `pdf_processing_using_unstructured.py` — Uses the `unstructured` library (hi-res strategy) with optional table structure inference. Writes `output.json`.
- `pdf_processing_using_llm.py` — Sends the PDF to Google Gemini and returns a well-defined JSON per page. Writes `output.json`.
- `sample.pdf` — Example input file.
- `pyproject.toml` — Dependencies.

---


## Setup Instructions

### 1. Clone the Repository

```powershell
git clone https://github.com/yaaashhh725/pdf2json.git  
cd pdf2json
```

### 2. Python Environment and Dependency Installation (using `uv`)

This project uses [`uv`](https://docs.astral.sh/uv/) for fast Python package management and virtual environment creation. It relies on `pyproject.toml` for dependencies and `uv.lock` for locked versions.

Ensure you have Python 3.8+ and `uv` installed. Then, create a virtual environment and install dependencies directly using `uv`:

```bash
uv sync
```

*Note: `uv sync` will also create and manage a virtual environment by default (usually in `.venv`). If you want it to use the `venv` folder you created, you might need to adjust the command or environment variables accordingly, or just use `uv pip install .` within your activated `venv`.*

*Alternatively, you can manually create virtual enviornment and install the dependencies*

```bash
# Create and activate a virtual environment named 'venv'
uv venv venv
# On Windows (PowerShell)
.\venv\Scripts\Activate.ps1
# On macOS/Linux
# source venv/bin/activate

# Install dependencies using uv (automatically reads pyproject.toml)
uv pip install .
```

Notes and system packages:

- `camelot-py` may require Ghostscript on Windows for some table detection workflows. If you use the PyMuPDF path only, Camelot is optional.
- The `unstructured` pipeline can leverage extra backends (e.g., Tesseract/Poppler) for OCR or image-based PDFs. For text-based PDFs, the defaults often suffice.

### 3. Gemini API Key

Create a `.env` file in the project root with your GEMINI API Key:

```env
GEMINI_API_KEY=your_api_key_here
```

---

## Usage

Place your input PDF at the project root as `sample.pdf`, or update the path in the scripts.

### 1) PyMuPDF-based parser

Parses text blocks, headings, tables (via multiple detectors), and embedded images. Produces hierarchical content and saves extracted images.

```powershell
uv run pdf_processing.py
```

Outputs:

- `structured_output.json` — Hierarchical document structure across pages
- `images/` — Extracted embedded images per page

### 2) Unstructured pipeline

Uses `unstructured.partition.pdf` with `strategy="hi_res"` and `infer_table_structure=True`.

```powershell
uv run pdf_processing_using_unstructured.py
```

Outputs:

- `output.json` — Page-wise list of content blocks (paragraphs, tables as HTML->rows, images as charts)

### 3) LLM (Gemini) extractor

Uploads the PDF to Gemini and returns a strict per-page JSON per the embedded schema.

```powershell
uv run pdf_processing_using_llm.py
```

Outputs:

- `output.json` — List of pages; each page contains ordered `content` with `type`, `section_title`, `subsection_title`, and `data`

---

## Output Formats

### PyMuPDF (`structured_output.json`)

Top-level keys include `document_name`, `total_pages`, `pages` (with page elements), and `hierarchical_content` grouping sections/subsections. Example (truncated):

```json
{
	"document_name": "sample.pdf",
	"total_pages": 3,
	"pages": [
		{ "page_number": 1, "elements": [ { "type": "paragraph", "text": "..." } ] }
	],
	"hierarchical_content": [
		{
			"type": "section",
			"title": "1. Introduction",
			"level": 2,
			"content": [
				{ "type": "paragraph", "text": "..." },
				{ "type": "table", "data": [["Col1","Col2"],["A","B"]] }
			]
		}
	]
}
```

### Unstructured (`output.json`)

For each page, returns an array of content blocks annotated with section/sub-section heuristics and table rows (if parsed from HTML):

```json
{
	"pages": [
		{
			"page_number": 1,
			"content": [
				{ "type": "paragraph", "section": "Intro", "sub_section": "Unknown", "text": "..." },
				{ "type": "table", "section": "Intro", "table_data": [["H1","H2"],["1","2"]] },
				{ "type": "chart", "description": "Image or chart detected on page 1" }
			]
		}
	]
}
```

### LLM / Gemini (`output.json`)

Returns a strict list of page objects. Each content block must be one of `paragraph`, `table`, or `chart`.

```json
[
	{
		"page_number": 1,
		"content": [
			{ "type": "paragraph", "section_title": null, "subsection_title": null, "data": "..." },
			{ "type": "table", "section_title": "1. Intro", "subsection_title": "1.1 Scope", "data": [["H1","H2"],["1","2"]] },
			{ "type": "chart", "section_title": "2. Metrics", "subsection_title": null, "data": "A pie chart showing ..." }
		]
	}
]
```

---

## Comparison

| Method | Time Taken (s) | Accuracy (Notes) |
|-------|----------------:|------------------|
| PyMuPDF | 211s | Relatively Low |
| Unstructured | 301s | Moderate |
| LLM (Gemini-2.5-pro) | 385s | Most Accurate |

Guidance for evaluation:

- Time: Measure end-to-end wall-clock time on the sample PDF with 17 pages containing complex mixture of text, images and tables.
- Accuracy: Judge paragraph continuity, heading detection, table structure fidelity, and chart identification.

---

## Tips & Troubleshooting

- If `camelot-py` fails or isn’t installed, PyMuPDF logic will still parse text; table extraction falls back to heuristics.
- For scanned/image-only PDFs, consider enabling OCR in the Unstructured pipeline or pre-OCR with Tesseract.
- Gemini usage requires internet and a valid `GEMINI_API_KEY`; costs and rate limits apply.
- Windows path quoting: use backslashes or raw strings when changing file paths in scripts.