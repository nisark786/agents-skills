import json
from pathlib import Path
from app import app
Path(__file__).with_name("openapi.json").write_text(json.dumps(app.openapi(),sort_keys=True,indent=2)+"\n")
