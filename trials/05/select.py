"""Look for sequential public decisions in unseen Vegas files."""

from hashlib import sha256
from pathlib import Path
import re


def candidate(f):
    old = ("auction", "tictactoe", "monty", "odds", "market", "quota", "prisoners",
           "bribedarbitrator", "puzzle", "dataavailability", "congestionrouting",
           "threewaylottery", "spinthedial", "rumorforwarding", "stakingslashing",
           "micropaymentchannel")
    if any(name in f.name.lower() for name in old):
        return False
    source = re.sub("//[^\n]*", "", f.read_text())
    yields = re.findall(r"\byield\s+([^;]+);", source)
    return (len(yields) >= 2 and not re.search(r"\b(commit|reveal|random)\b", source)
            and all(len(re.findall(r"\b[A-Z]\w*\s*\(", y)) == 1 for y in yields))


frame = [f for f in Path("../vegas/examples").glob("*.vg") if candidate(f)]
print(f"{len(frame)} candidates")
for f in sorted(frame, key=lambda f: sha256(("las-trial-05/" + f.name).encode()).digest())[:2]:
    print(sha256(f.read_bytes()).hexdigest(), f)
