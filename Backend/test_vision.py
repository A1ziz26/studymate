import json
import sys
import traceback

from app.qparse_vlm import parse_question_vision

try:
    r = parse_question_vision(open(sys.argv[1], "rb").read())
    r.pop("preview")
    print(json.dumps(r, indent=2, ensure_ascii=False))
except Exception:
    traceback.print_exc()