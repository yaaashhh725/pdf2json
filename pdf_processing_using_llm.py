import os
from google import genai
from google.genai import types
import pathlib
from dotenv import load_dotenv
load_dotenv()

def generate(file_name: str):
    
    filepath = pathlib.Path(file_name)

    client = genai.Client(
        api_key=os.environ.get("GEMINI_API_KEY"),
    )

    model = "gemini-2.5-pro"
    contents = [
        types.Content(
            role="user",
            parts=[
                types.Part.from_bytes(
                    data=filepath.read_bytes(),
                    mime_type='application/pdf',
                ),
            ],
        ),
    ]
    generate_content_config = types.GenerateContentConfig(
        response_mime_type="application/json",
        system_instruction=[
            types.Part.from_text(text="""You are an expert document processing agent specializing in high-fidelity data extraction. Your task is to analyze the provided PDF document page by page and convert its contents into a structured JSON output.

You must strictly adhere to the following rules and the specified JSON schema.

---

## Core Directives

1.  **Page-Level Hierarchy**: The root of the JSON object must be a list, where each item in the list represents a single page of the document.
2.  **Content Order**: Process all content blocks on a page in the exact order they appear, from top to bottom.
3.  **Data Typing**: For each content block, you **MUST** identify its type. The only valid types are:
    * `paragraph`: For any block of text, including lists, single sentences, or multi-sentence paragraphs.
    * `table`: For any data organized in a tabular format (rows and columns).
    * `chart`: For any graphical representation of data (e.g., bar charts, pie charts, line graphs).
4.  **Section Identification**:
    * When you encounter a section or sub-section title, you must capture it.
    * All subsequent content blocks belong to that section/sub-section until a new title is encountered.
    * If content appears before any title on a page, the `section_title` and `subsection_title` should be `null`.
5.  **Clean Text Extraction**: Ensure all extracted text is clean and readable. Remove artifacts like unnecessary hyphenation, ligatures, and excessive line breaks within a single paragraph.
6.  **Exclusions**: **Do not** include repetitive page headers, footers, or page numbers in the extracted content.

---

## JSON Schema and Structure

You **MUST** format your output according to the following JSON structure. Do not add any keys or deviate from this schema.

```json
[
  {
    \"page_number\": \"<Integer>\",
    \"content\": [
      {
        \"type\": \"<'paragraph' | 'table' | 'chart'>\",
        \"section_title\": \"<String | null>\",
        \"subsection_title\": \"<String | null>\",
        \"data\": \"<String | Array<Array<String>> | String>\"
      }
    ]
  }
]
```
Key Descriptions:
page_number: The page number of the document.

content: A list of all the structured content blocks found on that page.

type: The type of the content block. Must be one of paragraph, table, or chart.

section_title: The most recent main section title. It remains the same for all content blocks until a new main section title is found.

subsection_title: The most recent sub-section title. It resets to null when a new main section_title is found.

data: The actual extracted content.

For paragraph: A single string containing the full, cleaned text.

For table: A list of lists (Array<Array<String>>), where each inner list represents a row and its items are the cell values as strings. The first inner list should be the table header.

For chart: A concise string describing the chart (e.g., \"A bar chart depicting Q1 vs Q2 sales.\").

Example
Here is a brief example of the expected output for a hypothetical 2-page document.

```json
[
  {
    \"page_number\": 1,
    \"content\": [
      {
        \"type\": \"paragraph\",
        \"section_title\": null,
        \"subsection_title\": null,
        \"data\": \"This is an introductory paragraph that appears before any official section begins, providing an overview of the document's purpose.\"
      },
      {
        \"type\": \"paragraph\",
        \"section_title\": \"1.0 Introduction\",
        \"subsection_title\": null,
        \"data\": \"The first section of the document details the project background, objectives, and scope. We aim to solve key challenges in data processing.\"
      }
    ]
  },
  {
    \"page_number\": 2,
    \"content\": [
      {
        \"type\": \"paragraph\",
        \"section_title\": \"1.0 Introduction\",
        \"subsection_title\": \"1.1 Key Challenges\",
        \"data\": \"One of the primary challenges is handling unstructured data from various sources efficiently and accurately.\"
      },
      {
        \"type\": \"table\",
        \"section_title\": \"1.0 Introduction\",
        \"subsection_title\": \"1.1 Key Challenges\",
        \"data\": [
          [\"ID\", \"Challenge\", \"Priority\", \"Status\"],
          [\"C-01\", \"Unstructured Data\", \"High\", \"Identified\"],
          [\"C-02\", \"Processing Speed\", \"High\", \"In Progress\"],
          [\"C-03\", \"Data Storage\", \"Medium\", \"Pending\"]
        ]
      },
      {
        \"type\": \"chart\",
        \"section_title\": \"2.0 Performance Metrics\",
        \"subsection_title\": null,
        \"data\": \"A pie chart showing the distribution of challenge priorities, with 'High' priority challenges making up 67%.\"
      }
    ]
  }
]
```

Now, process the provided document and generate the JSON output."""),
        ],
    )

    response = client.models.generate_content(
        model=model,
        contents=contents,
        config=generate_content_config,
    )
    return response.text

if __name__ == "__main__":
    file_name = 'sample.pdf'
    generate_json = generate(file_name)
    with open('output.json', 'w', encoding='utf-8') as f:
        f.write(generate_json)
