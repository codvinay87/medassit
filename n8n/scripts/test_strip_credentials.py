import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from strip_credentials import strip_workflow


def test_strip_credentials_removes_ids():
    sample = {
        "nodes": [
            {
                "name": "Send WhatsApp",
                "credentials": {"httpHeaderAuth": {"id": "12", "name": "My Token"}},
                "parameters": {"headerAuth": {"credential": "x"}},
            }
        ]
    }
    out = strip_workflow(sample)
    assert out["nodes"][0]["credentials"] == {}
    assert "headerAuth" not in out["nodes"][0]["parameters"]
    blob = json.dumps(out)
    assert "My Token" not in blob