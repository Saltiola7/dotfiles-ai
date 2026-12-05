import hashlib
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

base = None
for arg in sys.argv[1:]:
    p = Path(arg)
    cases = [
        (x.attrib["classname"], x.attrib["name"], tuple(y.tag for y in x if y.tag in {"failure", "error", "skipped"}))
        for x in ET.parse(p).iter("testcase")
    ]
    cases.sort()
    if not cases or len({x[:2] for x in cases}) != len(cases) or any(x[2] for x in cases):
        raise SystemExit(f"Invalid or non-green JUnit: {p}")
    if base is not None and cases != base:
        raise SystemExit(f"Nonmatching tests or results: {p}")
    base = cases
    print(p, len(cases), hashlib.sha256(repr(cases).encode()).hexdigest())
