import json
import pandas as pd
from unstructured.partition.pdf import partition_pdf
from collections import defaultdict
import os

class PDFParser:
    """
    A class to parse a PDF file and structure its content into a JSON format.
    The class identifies titles, paragraphs, tables, and images (as charts),
    and organizes them by page and section.
    """

    def __init__(self, file_path: str):
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"The file was not found at: {file_path}")
        self.file_path = file_path
        self.elements = None
        self.parsed_data = {"pages": []}

    def _extract_elements(self):
        """
        Uses the 'unstructured' library to partition the PDF into elements.
        We use the 'hi_res' strategy for better layout detection.
        """
        print("Extracting elements from PDF...")
        self.elements = partition_pdf(
            filename=self.file_path,
            strategy="hi_res",  # Use 'hi_res' for better accuracy
            infer_table_structure=True # Ensures table content is properly structured
        )

    def _process_elements(self):
        """
        Processes the extracted elements to build the structured JSON output.
        It keeps track of the current section and sub-section.
        """
        print("Processing extracted elements...")
        # A dictionary to group content by page number
        content_by_page = defaultdict(list)
        
        current_section = "Unknown"
        current_sub_section = "Unknown"

        for el in self.elements:
            page_number = el.metadata.page_number
            
            # --- Identify Section and Sub-section Titles ---
            if el.category == "Title":
                # A simple heuristic: check text length or style if possible
                # For this example, we'll assume shorter titles are sub-sections
                if len(el.text) < 50: # Arbitrary threshold
                    current_section = el.text
                    current_sub_section = "Unknown" # Reset sub-section
                else:
                    current_sub_section = el.text
                continue # Skip adding titles as separate content blocks

            # --- Map Element Types to JSON Types ---
            content_block = {
                "section": current_section,
                "sub_section": current_sub_section,
            }

            if el.category == "Table":
                content_block["type"] = "table"
                content_block["description"] = el.metadata.text_as_html
                # Convert HTML table to a list of lists
                try:
                    df = pd.read_html(el.metadata.text_as_html)[0]
                    content_block["table_data"] = [df.columns.values.tolist()] + df.values.tolist()
                except (ValueError, IndexError):
                    content_block["table_data"] = [] # Handle empty or unparsable tables
            
            elif el.category == "Image":
                # Treat images as potential charts
                content_block["type"] = "chart"
                content_block["description"] = f"Image or chart detected on page {page_number}"
                # NOTE: Extracting actual data from a chart image is a complex CV task.
                # Here, we just identify its presence.
            
            else: # NarrativeText, ListItem, etc.
                content_block["type"] = "paragraph"
                content_block["text"] = el.text

            content_by_page[page_number].append(content_block)

        # --- Assemble the final JSON structure ---
        for page_num in sorted(content_by_page.keys()):
            self.parsed_data["pages"].append({
                "page_number": page_num,
                "content": content_by_page[page_num]
            })

    def save_as_json(self, output_path: str):
        """Saves the parsed data to a JSON file."""
        print(f"Saving JSON output to {output_path}...")
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.parsed_data, f, ensure_ascii=False, indent=4)
        print("Done!")

    def parse(self, output_json_path: str):
        """Public method to run the full parsing pipeline."""
        self._extract_elements()
        self._process_elements()
        self.save_as_json(output_json_path)


# --- Example Usage ---
if __name__ == "__main__":
    # Make sure to replace this with the actual path to your PDF file
    pdf_path = "sample.pdf"
    output_path = "output.json"

    try:
        parser = PDFParser(file_path=pdf_path)
        parser.parse(output_json_path=output_path)
    except FileNotFoundError as e:
        print(e)
    except Exception as e:
        print(f"An unexpected error occurred: {e}")