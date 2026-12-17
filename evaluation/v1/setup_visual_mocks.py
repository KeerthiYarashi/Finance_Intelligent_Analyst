import os
import sys
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'finance-rag')))

from storage.postgres import PostgresStorage
from multimodal.vlm_gateway import VLMGateway, process_evidence_to_visual
from multimodal.embed_visual import embed_visual_evidence
from embeddings.embedder import Embedder

WS = "workspace_default"
CO = "microsoft"

def setup():
    db = PostgresStorage()
    
    # 5 Mocked figures based on the evidence IDs found
    mock_data = {
        "mocked_path_ev_dbb47ad5.png": {
            "figure_type": "bar_chart",
            "title": "Microsoft Cloud Revenue FY25 vs FY26",
            "x_axis": "Quarters",
            "y_axis": "Revenue (Billions)",
            "units": "Billions USD",
            "observations": ["Significant growth in FY26 Q1 compared to FY25 Q1."],
            "numeric_values": ["FY25 Q1: 31.8", "FY26 Q1: 38.9"],
            "uncertainties": []
        },
        "mocked_path_ev_e45e5be9.png": {
            "figure_type": "line_chart",
            "title": "Operating Expenses Trend",
            "x_axis": "Fiscal Year",
            "y_axis": "Expenses",
            "units": "Millions",
            "observations": ["Upward trend driven by cloud infrastructure investments."],
            "numeric_values": ["FY24: 15000", "FY25: 18500"],
            "uncertainties": ["Exact values for mid-year not explicitly labeled"]
        },
        "mocked_path_ev_e935f478.png": {
            "figure_type": "pie_chart",
            "title": "Revenue Breakdown by Segment",
            "x_axis": None,
            "y_axis": None,
            "units": "Percentage",
            "observations": ["Intelligent Cloud is the largest segment."],
            "numeric_values": ["Intelligent Cloud: 43%", "Productivity and Business Processes: 32%", "More Personal Computing: 25%"],
            "uncertainties": []
        },
        "mocked_path_ev_bdb3aa15.png": {
            "figure_type": "scatter_plot",
            "title": "R&D Spend vs Revenue Growth",
            "x_axis": "R&D Spend",
            "y_axis": "Revenue Growth %",
            "units": "Percentage / Billions",
            "observations": ["Positive correlation between R&D spend and revenue growth."],
            "numeric_values": ["High cluster around 15% growth"],
            "uncertainties": []
        },
        "mocked_path_ev_03cec970.png": {
            "figure_type": "waterfall_chart",
            "title": "Net Income Bridge FY24 to FY25",
            "x_axis": "Drivers",
            "y_axis": "Net Income",
            "units": "Billions",
            "observations": ["Cloud gross margin is the biggest positive driver."],
            "numeric_values": ["Start: 72.4", "Cloud impact: +12.1", "End: 88.1"],
            "uncertainties": []
        }
    }
    
    fixture_path = os.path.join(os.path.dirname(__file__), "visual_fixtures.json")
    with open(fixture_path, "w") as f:
        json.dump(mock_data, f, indent=2)
        
    vlm = VLMGateway(use_mock=True, mock_fixture_path=fixture_path)
    
    evidence_ids = ["ev_dbb47ad5", "ev_e45e5be9", "ev_e935f478", "ev_bdb3aa15", "ev_03cec970"]
    
    with db.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM evidence WHERE evidence_id = ANY(%s)", (evidence_ids,))
            records = cur.fetchall()
            
    print(f"Found {len(records)} matching evidence records to convert to visual evidence.")
    
    for rec in records:
        vev = process_evidence_to_visual(rec, vlm)
        db.save_visual_evidence(vev)
        print(f"Saved visual evidence for {rec['evidence_id']}")
        
    # Now embed them
    embedder = Embedder()
    embed_visual_evidence(db, embedder, WS, CO)
    print("Visual evidence setup complete.")

if __name__ == "__main__":
    setup()
