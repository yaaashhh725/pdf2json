import fitz  # PyMuPDF
import camelot
import pandas as pd
import json
import os
import re
from typing import List, Dict, Any, Tuple

def clean_text(text: str) -> str:
    """Clean and normalize extracted text."""
    if not text:
        return ""
    
    # Remove excessive whitespace
    text = re.sub(r'\s+', ' ', text)
    
    # Fix hyphenated words at line breaks
    text = re.sub(r'-\s+', '', text)
    
    # Remove standalone punctuation
    text = re.sub(r'^\s*[^\w\s]\s*$', '', text)
    
    return text.strip()

def detect_chart_keywords(text: str) -> bool:
    """Detect if text contains chart/figure indicators."""
    chart_keywords = [
        'figure', 'fig.', 'chart', 'graph', 'diagram', 'plot',
        'illustration', 'image', 'picture', 'map', 'schema'
    ]
    text_lower = text.lower()
    return any(keyword in text_lower for keyword in chart_keywords)

def is_within_bbox(element_bbox: Tuple[float, float, float, float], 
                  container_bbox: Tuple[float, float, float, float], 
                  tolerance: float = 2.0) -> bool:
    """Check if an element's bounding box is within a container's bounding box."""
    x0, y0, x1, y1 = element_bbox
    tx0, ty0, tx1, ty1 = container_bbox
    return (x0 >= tx0 - tolerance and y0 >= ty0 - tolerance and 
            x1 <= tx1 + tolerance and y1 <= ty1 + tolerance)

def detect_table_structure(page) -> List[Tuple[float, float, float, float]]:
    """Detect potential table areas using multiple methods."""
    table_bboxes = []
    
    # Method 1: Use Camelot
    try:
        tables = camelot.read_pdf(page.parent.name, pages=str(page.number + 1), flavor='stream')
        for table in tables:
            if hasattr(table, '_bbox'):
                table_bboxes.append(table._bbox)
    except:
        pass
    
    # Method 2: Detect using PyMuPDF's table detection
    try:
        tables = page.find_tables()
        for table in tables:
            table_bboxes.append(table.bbox)
    except:
        pass
    
    # Method 3: Heuristic detection based on text alignment
    blocks = page.get_text("dict")["blocks"]
    potential_tables = []
    
    for block in blocks:
        if block['type'] == 0 and "lines" in block:
            lines = block['lines']
            if len(lines) >= 3:  # At least 3 rows
                # Check for consistent spacing/alignment
                char_positions = []
                for line in lines:
                    positions = []
                    for span in line['spans']:
                        text = span['text'].strip()
                        if text and ('\t' in text or '  ' in text):  # Multiple spaces or tabs
                            positions.extend([span['bbox'][0], span['bbox'][2]])
                    if positions:
                        char_positions.append(positions)
                
                if len(char_positions) >= 2:
                    # Simple heuristic: if multiple lines have similar character positions
                    potential_tables.append(block['bbox'])
    
    table_bboxes.extend(potential_tables)
    return table_bboxes

def classify_element_type(text: str, font_size: float, font_flags: int, bbox: Tuple[float, float, float, float]) -> Tuple[str, int]:
    """Classify text element type and hierarchy level."""
    text = text.strip()
    
    if not text:
        return "empty", 0
    
    # Check for chart/figure references
    if detect_chart_keywords(text):
        return "chart", 0
    
    # Font size based classification
    if font_size > 20:
        return "title", 1
    elif font_size > 16:
        return "heading", 2
    elif font_size > 14:
        return "heading", 3
    elif font_size > 12:
        return "heading", 4
    
    # Check font flags (bold, italic)
    is_bold = bool(font_flags & 2**4)
    
    if is_bold and len(text) < 100:
        return "heading", 5
    
    # Pattern-based classification
    if re.match(r'^\d+\.?\s+[A-Z]', text):  # "1. Introduction" or "1 Introduction"
        return "heading", 3
    elif re.match(r'^[A-Z][A-Z\s]+$', text) and len(text) < 50:  # ALL CAPS short text
        return "heading", 4
    elif text.endswith(':') and len(text) < 100:
        return "heading", 5
    
    return "paragraph", 0

def extract_table_data(page, bbox: Tuple[float, float, float, float]) -> List[List[str]]:
    """Extract table data from a given bounding box area."""
    try:
        # Try to extract using PyMuPDF's table detection first
        tables = page.find_tables()
        for table in tables:
            if abs(table.bbox[0] - bbox[0]) < 10 and abs(table.bbox[1] - bbox[1]) < 10:
                return table.extract()
    except:
        pass
    
    # Fallback: extract text from the bounding box area
    rect = fitz.Rect(bbox)
    text_blocks = page.get_textbox(rect)
    
    if text_blocks:
        lines = text_blocks.split('\n')
        table_data = []
        for line in lines:
            if line.strip():
                # Simple splitting by multiple spaces or tabs
                row = re.split(r'\s{2,}|\t', line.strip())
                if len(row) > 1:
                    table_data.append(row)
        return table_data
    
    return []

def build_hierarchical_structure(elements: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Build hierarchical structure from flat list of elements."""
    result = []
    current_section = None
    current_subsection = None
    
    for element in elements:
        element_type = element.get('type', 'paragraph')
        level = element.get('level', 0)
        
        if element_type in ['title', 'heading']:
            if level <= 2:  # Main section
                if current_section:
                    result.append(current_section)
                
                current_section = {
                    'type': 'section',
                    'title': element['text'],
                    'level': level,
                    'page': element['page'],
                    'content': []
                }
                current_subsection = None
            
            elif level <= 4:  # Subsection
                if not current_section:
                    current_section = {
                        'type': 'section',
                        'title': 'Untitled Section',
                        'level': 1,
                        'page': element['page'],
                        'content': []
                    }
                
                if current_subsection:
                    current_section['content'].append(current_subsection)
                
                current_subsection = {
                    'type': 'subsection',
                    'title': element['text'],
                    'level': level,
                    'page': element['page'],
                    'content': []
                }
            
            else:  # Minor heading
                target_container = current_subsection if current_subsection else current_section
                if not target_container:
                    target_container = {
                        'type': 'section',
                        'title': 'Untitled Section',
                        'level': 1,
                        'page': element['page'],
                        'content': []
                    }
                    current_section = target_container
                
                target_container['content'].append({
                    'type': 'heading',
                    'text': element['text'],
                    'level': level,
                    'page': element['page']
                })
        
        else:  # Content elements (paragraphs, tables, charts, images)
            target_container = current_subsection if current_subsection else current_section
            
            if not target_container:
                target_container = {
                    'type': 'section',
                    'title': 'Content',
                    'level': 1,
                    'page': element['page'],
                    'content': []
                }
                current_section = target_container
            
            target_container['content'].append(element)
    
    # Add the last section
    if current_subsection:
        current_section['content'].append(current_subsection)
    if current_section:
        result.append(current_section)
    
    return result

def parse_pdf_to_json(pdf_path: str) -> Dict[str, Any]:
    """
    Parse PDF to hierarchical JSON structure maintaining document organization.
    """
    if not os.path.exists(pdf_path):
        return {"error": "File not found"}
    
    try:
        doc = fitz.open(pdf_path)
    except Exception as e:
        return {"error": f"Failed to open PDF: {str(e)}"}
    
    output_json = {
        "document_name": os.path.basename(pdf_path),
        "total_pages": len(doc),
        "pages": []
    }
    
    # Create images directory
    image_dir = "images"
    os.makedirs(image_dir, exist_ok=True)
    
    all_elements = []
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        print(f"Processing page {page_num + 1}/{len(doc)}")
        
        page_elements = []
        
        # 1. Detect table areas
        table_bboxes = detect_table_structure(page)
        
        # 2. Extract tables
        for i, bbox in enumerate(table_bboxes):
            table_data = extract_table_data(page, bbox)
            if table_data and len(table_data) > 1:  # Must have header + data
                page_elements.append({
                    'type': 'table',
                    'page': page_num + 1,
                    'data': table_data,
                    'bbox': bbox,
                    'sort_key': bbox[1]  # y-coordinate for sorting
                })
        
        # 3. Extract text elements
        blocks = page.get_text("dict")["blocks"]
        
        for block in blocks:
            if block['type'] == 0 and "lines" in block:  # Text block
                block_bbox = tuple(block['bbox'])
                
                # Skip if within table area
                if any(is_within_bbox(block_bbox, t_bbox) for t_bbox in table_bboxes):
                    continue
                
                try:
                    # Extract text and formatting
                    text_parts = []
                    font_sizes = []
                    font_flags = []
                    
                    for line in block["lines"]:
                        for span in line["spans"]:
                            text_part = span['text'].strip()
                            if text_part:
                                text_parts.append(text_part)
                                font_sizes.append(span.get('size', 12))
                                font_flags.append(span.get('flags', 0))
                    
                    if not text_parts:
                        continue
                    
                    text = " ".join(text_parts)
                    text = clean_text(text)
                    
                    if not text or len(text) < 3:
                        continue
                    
                    # Use first span's formatting for classification
                    avg_font_size = sum(font_sizes) / len(font_sizes)
                    primary_flags = font_flags[0] if font_flags else 0
                    
                    element_type, level = classify_element_type(
                        text, avg_font_size, primary_flags, block_bbox
                    )
                    
                    element = {
                        'type': element_type,
                        'text': text,
                        'page': page_num + 1,
                        'bbox': block_bbox,
                        'sort_key': block_bbox[1]
                    }
                    
                    if level > 0:
                        element['level'] = level
                    
                    page_elements.append(element)
                    
                except (IndexError, KeyError) as e:
                    continue
        
        # 4. Extract images
        images = page.get_images(full=True)
        for img_index, img in enumerate(images):
            xref = img[0]
            try:
                base_image = doc.extract_image(xref)
                image_bytes = base_image["image"]
                image_ext = base_image["ext"]
                image_filename = f"page{page_num+1}_img{img_index}.{image_ext}"
                
                with open(os.path.join(image_dir, image_filename), "wb") as img_file:
                    img_file.write(image_bytes)
                
                img_rect = page.get_image_rects(xref)[0] if page.get_image_rects(xref) else None
                img_bbox = img_rect if img_rect else (0, 0, 100, 100)
                
                page_elements.append({
                    'type': 'image',
                    'filename': image_filename,
                    'page': page_num + 1,
                    'bbox': tuple(img_bbox),
                    'sort_key': img_bbox[1] if img_rect else 999999
                })
                
            except Exception as e:
                print(f"Error extracting image {img_index} on page {page_num+1}: {e}")
        
        # 5. Sort elements by vertical position
        page_elements.sort(key=lambda x: x['sort_key'])
        
        # 6. Clean up elements (remove internal data)
        for element in page_elements:
            element.pop('bbox', None)
            element.pop('sort_key', None)
        
        # Add to all elements for global hierarchy
        all_elements.extend(page_elements)
        
        # Store page-level data
        output_json['pages'].append({
            'page_number': page_num + 1,
            'elements': page_elements
        })
    
    # 7. Build hierarchical structure
    hierarchical_content = build_hierarchical_structure(all_elements)
    output_json['hierarchical_content'] = hierarchical_content
    
    doc.close()
    return output_json

# Example usage
if __name__ == "__main__":
    pdf_file_path = "sample.pdf"
    
    if not os.path.exists(pdf_file_path):
        print(f"'{pdf_file_path}' not found. Please provide a valid PDF file path.")
    else:
        print("Starting PDF processing...")
        structured_data = parse_pdf_to_json(pdf_file_path)
        
        if "error" in structured_data:
            print(f"Error: {structured_data['error']}")
        else:
            output_json_path = "structured_output.json"
            with open(output_json_path, 'w', encoding='utf-8') as f:
                json.dump(structured_data, f, indent=2, ensure_ascii=False)
            
            print(f"\n Processing complete!")
            print(f" Document: {structured_data['document_name']}")
            print(f" Total pages: {structured_data['total_pages']}")
            print(f" Hierarchical sections: {len(structured_data['hierarchical_content'])}")
            print(f" Output saved to: {output_json_path}")