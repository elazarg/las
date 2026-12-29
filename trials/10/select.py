"""Look at every matching file in the sibling Lean example collection."""
from hashlib import sha256
from pathlib import Path
import re


for file in sorted(Path("../GameTheory/GameTheory/Examples").glob("*.lean")):
    source = file.read_text()
    if all(re.search(term, source, re.I) for term in ("Bool", "utility", "simultaneous|joint")):
        print(sha256(file.read_bytes()).hexdigest(), file)
