import os
from pathlib import Path
from docx import Document
from pptx import Presentation
from PIL import Image, ImageDraw, ImageFont

def create_fixtures():
    base_dir = Path(os.path.dirname(__file__)) / "fixtures"
    base_dir.mkdir(exist_ok=True)
    
    # 1. Create DOCX
    docx_path = base_dir / "test.docx"
    doc = Document()
    doc.add_heading('Test Document Heading', level=1)
    doc.add_paragraph('This is a test paragraph for DOCX parsing.')
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = 'Metric'
    table.cell(0, 1).text = 'Value'
    table.cell(1, 0).text = 'Revenue'
    table.cell(1, 1).text = '$100M'
    doc.save(docx_path)
    print(f"Created {docx_path}")
    
    # 2. Create PPTX
    pptx_path = base_dir / "test.pptx"
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1]) # Title and Content
    slide.shapes.title.text = "Test Slide Title"
    slide.placeholders[1].text = "This is a bullet point on a slide."
    prs.save(pptx_path)
    print(f"Created {pptx_path}")
    
    # 3. Create Image (PNG)
    png_path = base_dir / "test.png"
    img = Image.new('RGB', (400, 200), color='white')
    d = ImageDraw.Draw(img)
    # Just draw some text
    d.text((10,10), "This is a test image.", fill=(0,0,0))
    d.text((10,50), "Revenue: $90,007 million", fill=(0,0,0))
    img.save(png_path)
    print(f"Created {png_path}")

if __name__ == "__main__":
    create_fixtures()
