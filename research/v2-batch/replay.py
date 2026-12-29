"""Run with Python 3 and a built V2. All edits use a temporary copy."""
from hashlib import sha256
from itertools import product
from pathlib import Path
from shutil import copy2
from subprocess import run
from tempfile import TemporaryDirectory
import sys

HERE = Path(__file__).resolve().parent
DEFAULT = HERE.parents[2] / "v/.lake/build/bin/v"
if not DEFAULT.exists():
    DEFAULT = HERE.parents[2] / "v/greenfield/.lake/build/bin/v2"


def check(root, *args, contains="", fails=False):
    p = run([root / "v2", *map(str, args)], cwd=root, capture_output=True, text=True)
    output = p.stdout + p.stderr
    if p.returncode != int(fails) or contains not in output:
        raise AssertionError((args, p.returncode, output))
    return output.strip()


def source(widths, name):
    text = (HERE / name).read_text()
    a, b = widths
    return (text.replace("claim(data, 3)", f"claim(data, {a})")
                .replace("claim(offsets, 2)", f"claim(offsets, {b})")
                .replace("reserve offsets 2", f"reserve offsets {b}"))


def verify_example(root):
    check(root, "check", "private-rejected.vlib", fails=True, contains="cannot open private")
    for path in HERE.glob("*.v2"):
        check(root, "check", path.name, contains="verified steps=")
    for name in ("release", "publish", "early"):
        check(root, "compare", name+".v2", name+"-offsets.v2", 2, contains="same drops")
        check(root, "relink", name+"-offsets.v2", "offsets.vlib", "records.vlib",
              contains="relinked client")
    check(root, "compare", "retry.v2", "retry-offsets.v2", 2, fails=True, contains="at 5 cells")
    check(root, "relink", "retry.v2", "records.vlib", "offsets.vlib", contains="cells>=7")
    print(check(root, "relink", "retry-offsets.v2", "offsets.vlib", "records.vlib",
                fails=True, contains="at 5 cells, expected drops=[[],[8,8]], observed drops=[[],[]]"))
    for name, bound in [("retry", 7), ("retry-offsets", 4), ("early", 3), ("early-offsets", 3)]:
        print(name, check(root, "require", name+".v2", 24, 2, "--drops", "-", "8,8",
                          contains=f"minimum cells={bound} "))
    print(check(root, "explore", "retry.v2", 2))


def sweep(root):
    # A and B start empty, so a successful first request claims exactly its width.
    for a, b in product(range(4), repeat=2):
        for name in ("records.vlib", "offsets.vlib"):
            (root/name).write_text(source((a, b), name))
        for old, new in [("records", "offsets"), ("offsets", "records")]:
            check(root, "check", new+".vlib", "--against", old+".vlib")
        for action in ("release", "publish", "early", "retry"):
            left, right = action+".v2", action+"-offsets.v2"
            for path in (left, right):
                # Drop the original fixed example's header for the new sizes.
                code = source((a, b), path)
                body = code.split("pool steps", 1)[1].split("{", 1)[1]
                (root/path).write_text(code.split("pool steps", 1)[0] + "pool {" + body)
            differs = action == "retry" and a > 0 and b > 0
            check(root, "compare", left, right, 2, fails=differs,
                  contains=f"at {2+max(a,b)} cells," if differs else "same drops")
            if action in ("early", "retry"):
                bounds = ((max(2, b+1),)*2 if action == "early"
                          else (2+a+b if b else 2, 2+b))
                for path, expected in zip((left, right), bounds):
                    check(root, "require", path, 100, 2, "--drops", "-", ",".join(["8"]*b) or "-",
                          contains=f"minimum cells={expected} ")
    print("16 width pairs, 32 provider checks, 64 comparisons and 64 thresholds passed.")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        root = Path(folder)
        copy2(sys.argv[1] if len(sys.argv) > 1 else DEFAULT, root/"v2")
        print("V2 SHA-256", sha256((root/"v2").read_bytes()).hexdigest(), flush=True)
        for path in [*HERE.glob("*.v2"), *HERE.glob("*.vlib")]:
            copy2(path, root/path.name)
        verify_example(root)
        sweep(root)
