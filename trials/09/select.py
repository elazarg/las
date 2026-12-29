"""One unseen sequential target and one with a joint request."""

from hashlib import sha256
from pathlib import Path
import re


def group(f):
    old = ("auction", "tictactoe", "monty", "odds", "market", "quota", "prisoners",
           "bribedarbitrator", "puzzle", "dataavailability", "congestionrouting",
           "threewaylottery", "spinthedial", "rumorforwarding", "stakingslashing",
           "micropaymentchannel", "claimfraud", "ultimatum", "privacynoise", "randomleader", "centipede", "committee")
    if any(name in f.name.lower() for name in old):
        return None
    source = re.sub("//[^\n]*", "", f.read_text())
    if re.search(r"\b(commit|reveal|random|sample)\b", source):
        return None
    yields = re.findall(r"\byield\s+([^;]+);", source)
    if any(y.startswith("or null") and len(re.findall(r"\w+\s*\(", y)) >= 2
           for y in yields):
        return "joint"
    if len(yields) >= 2 and all(len(re.findall(r"\b[A-Z]\w*\s*\(", y)) == 1
                                for y in yields):
        return "sequential"


files = {f: group(f) for f in Path("../vegas/examples").glob("*.vg")}
for kind in ("sequential", "joint"):
    frame = [f for f in files if files[f] == kind]
    if frame:
        f = min(frame, key=lambda f: sha256(("las-trial-09/" + f.name).encode()).digest())
        print(sha256(f.read_bytes()).hexdigest(), f)
    else:
        print("empty", kind)
