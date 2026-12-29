"""New targets for the staged commitment protocol."""

from hashlib import sha256
from pathlib import Path
import re


def candidate(f):
    old = ("auction", "tictactoe", "monty", "odds", "market", "quota", "prisoners",
           "bribedarbitrator", "puzzle", "dataavailability", "congestionrouting",
           "threewaylottery", "spinthedial", "rumorforwarding")
    if any(name in f.name.lower() for name in old):
        return False
    source = re.sub("//[^\n]*", "", f.read_text())
    yields = re.findall(r"\byield\s+([^;]+);", source)
    return any(y.startswith("or null") and len(re.findall(r"\w+\s*\(", y)) >= 2 for y in yields)


frame = [f for f in Path("../vegas/examples").glob("*.vg") if candidate(f)]
print(f"{len(frame)} candidates")
for f in sorted(frame, key=lambda f: sha256(("las-trial-04/" + f.name).encode()).digest())[:2]:
    print(sha256(f.read_bytes()).hexdigest(), f)
