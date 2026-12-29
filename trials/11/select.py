"""Remaining Vegas sources with at least two yields and no explicit chance."""

from hashlib import sha256
from pathlib import Path
import re

samples = [Path(f"trials/{i:02}/sample.txt") for i in (*range(1, 8), 9)]
previous = {line.split()[-1] for path in samples
            for line in path.read_text().splitlines() if line.endswith(".vg")}
old = ("auction", "tictactoe", "monty", "odds", "market", "quota", "prisoners")
for path in sorted(Path("../vegas/examples").glob("*.vg")):
    if str(path) in previous or any(name in path.name.lower() for name in old):
        continue
    source = re.sub("//[^\n]*", "", path.read_text())
    if len(re.findall(r"\byield\s+([^;]+);", source)) >= 2 and not re.search(
            r"\b(random|sample)\b", source):
        print(sha256(path.read_bytes()).hexdigest(), path)
