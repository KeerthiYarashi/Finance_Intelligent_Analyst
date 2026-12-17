"""
Figure Extraction Engine for Finance Intelligent Analyst.
Extracts high-resolution visual chart images from Microsoft earnings presentation decks.
Saves images into data/extracted_figures/ and outputs figures_manifest.json.
Reports counts of extracted charts and skipped decorative/disclaimer slides.
"""
import os
import io
import glob
import json
import pypdf
from PIL import Image

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SLIDES_DIR = os.path.join(BASE_DIR, "data", "raw", "v1", "microsoft", "earning")
OUT_DIR = os.path.join(BASE_DIR, "data", "extracted_figures")

def extract_all_figures():
    os.makedirs(OUT_DIR, exist_ok=True)
    slide_files = sorted(glob.glob(os.path.join(SLIDES_DIR, "*.pdf")))
    
    manifest = {
        "metadata": {
            "description": "Visual chart and figure extraction from corporate presentation slide decks",
            "source_directory": os.path.relpath(SLIDES_DIR, BASE_DIR),
            "output_directory": os.path.relpath(OUT_DIR, BASE_DIR)
        },
        "figures": []
    }
    
    total_found = 0
    total_kept = 0
    total_skipped = 0
    
    for s_path in slide_files:
        doc_name = os.path.basename(s_path)
        doc_base = os.path.splitext(doc_name)[0]
        reader = pypdf.PdfReader(s_path)
        
        for p_idx, page in enumerate(reader.pages):
            page_num = p_idx + 1
            images = list(page.images)
            if not images:
                continue
                
            total_found += 1
            img_obj = images[0]
            im = Image.open(io.BytesIO(img_obj.data))
            width, height = im.size
            file_bytes = len(img_obj.data)
            
            # Classification rule:
            # Page 1 = Title slide (decorative)
            # Page 2 = Forward-looking disclaimer (text disclaimer)
            # Last page or blank/small = Appendix closing
            # Pages 3 to N-1 = Financial tables, segment charts, CapEx graphs, RPO bars
            is_decorative = False
            skip_reason = None
            
            if page_num == 1:
                is_decorative = True
                skip_reason = "Title slide cover image (no financial data)"
            elif page_num == 2:
                is_decorative = True
                skip_reason = "Forward-looking safe harbor legal disclaimer"
            elif page_num >= len(reader.pages):
                is_decorative = True
                skip_reason = "Appendix / closing slide"
            elif width < 400 or height < 300:
                is_decorative = True
                skip_reason = f"Low resolution decorative graphic ({width}x{height})"
                
            out_filename = f"{doc_base}_slide_{page_num:02d}.png"
            out_filepath = os.path.join(OUT_DIR, out_filename)
            rel_filepath = os.path.relpath(out_filepath, BASE_DIR)
            
            # Save the image
            im.save(out_filepath, "PNG")
            
            fig_entry = {
                "figure_id": f"FIG_{doc_base}_P{page_num:02d}",
                "document": doc_name,
                "page": page_num,
                "image_path": rel_filepath,
                "resolution": [width, height],
                "size_bytes": file_bytes,
                "is_financial_chart": not is_decorative,
                "skip_reason": skip_reason
            }
            manifest["figures"].append(fig_entry)
            
            if is_decorative:
                total_skipped += 1
            else:
                total_kept += 1
                
    manifest["summary"] = {
        "total_images_processed": total_found,
        "substantive_financial_charts_kept": total_kept,
        "decorative_or_disclaimer_slides_skipped": total_skipped
    }
    
    out_manifest_path = os.path.join(OUT_DIR, "figures_manifest.json")
    with open(out_manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        
    print(f"Figure Extraction Complete:")
    print(f"- Total slides processed: {total_found}")
    print(f"- Substantive financial chart figures extracted & kept: {total_kept}")
    print(f"- Decorative title/disclaimer slides identified & flagged: {total_skipped}")
    print(f"- Manifest saved to: {out_manifest_path}")
    return manifest

if __name__ == "__main__":
    extract_all_figures()
