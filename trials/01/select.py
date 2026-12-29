"""Print the deterministic sample and digests, without reading the other games."""

from hashlib import sha256
from pathlib import Path


def digest(data):
    return sha256(data).hexdigest()


frame = list(Path("../vegas/examples").glob("*.vg"))
assert len(frame) == 41
exclude = ("auction", "tictactoe", "monty", "odds", "market", "quota", "prisoners")
eligible = [f for f in frame if not any(word in f.name.lower() for word in exclude)]
print(f"{len(eligible)} eligible files")
for path in sorted(eligible, key=lambda f: digest(("las-trial-01/" + f.name).encode()))[:3]:
    print(digest(path.read_bytes()), path)
