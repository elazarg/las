"""Reproduce the V checks and compare with the self-contained Lean proof input."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
V = HERE.parents[2] / "v"
CLI = V / ".lake/build/bin/v"
DRAIN = V / "examples/lib/drain.vlib"


def invoke(*args, error=None):
    p = subprocess.run([CLI, *args], cwd=HERE, text=True, capture_output=True)
    out = p.stdout + p.stderr
    if error:
        assert p.returncode == 1 and error in out, out
    else:
        assert p.returncode == 0, out
    return out.strip()


def confirm_sources():
    drain = DRAIN.read_text()
    duet = (HERE / "duet.vlib").read_text()
    # vproc accepts only a self-contained source. Keep the procedure bodies verbatim.
    combined = ("export Duet, startPair, stepPair, stopPair;\n"
                + drain[drain.index("linear Drain"):drain.index("proc start(")]
                + duet[duet.index("linear Duet"):duet.index("proc startPair(")]
                + drain[drain.index("proc start("):]
                + duet[duet.index("proc startPair("):])
    assert combined == (HERE / "combined.vlib").read_text()
    assert invoke("interface", "duet.vlib") == invoke("interface", "combined.vlib")
    primed = (HERE / "primed-rejected.vlib").read_text()
    inline = (duet.replace("stopPair;", "stopPair, primed;", 1)
              + "\n" + primed[primed.index("proc primed"):primed.index("  call startPair")]
              + "  call start(a);\n  call start(b);\n" + duet[duet.index("  resume(a);"):])
    assert inline == (HERE / "inline.vlib").read_text()
    assert "ensures job.left\n" in invoke("check", "inline.vlib")
    exclusions = (HERE / "exclusions.vlib").read_text()
    assert primed.split(" {\n", 1)[1] == exclusions.split(" {\n", 1)[1]
    facts = invoke("interface", "exclusions.vlib")
    for side in ("left.first", "right.second"):
        for bound in (">= 1", "<= 0"):
            assert f"ensures job.right.{side}.length {bound}" in facts
    print("Both completion arms imply a length >= 1 and <= 0. Inline yield proved.")
    print(invoke("check", "primed-rejected.vlib", error="cannot prove ensures job.left"))


def turns(k):
    if k == 0:
        return "cancel(job) as (a,b);"
    return """
    resume(job);
    match job {
      left {
        unpack job as pair job;
        unpack pair as x y;
        push seen x;
        push seen y;
        drop x;
        drop y;
        """ + turns(k-1) + """
      }
      right { match job { left {} right {} } unpack job as a b; }
    }"""


def scenario(a, b, k):
    n = min(k, len(a), len(b))
    seen = [v for i in range(1, n+1) for v in (a[-i], b[-i])]
    drops = (a[:len(a)-n], b[:len(b)-n], seen)
    header = ", ".join(str(x) for x in drops)
    loads = "".join(f"push {name} {v}; " for name, xs in [('a', a), ('b', b)] for v in xs)
    return f'''use "duet.vlib";
pool steps 500 cells 40 frames 2 delivers ({header}) {{
  array a; array b; array seen;
  {loads}
  call startPair(a,b) as (job);
  {turns(k)}
  drop a; drop b; drop seen;
}}'''


def main():
    print("V SHA-256", sha256(CLI.read_bytes()).hexdigest())
    confirm_sources()
    print(invoke("portable", "one.v"))
    print(invoke("require", "one.v", "61", "2", "--drops", "10", "-", "20,30"))
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        # Copy the dependency beside the temporary client and adjust only its path.
        case = tmp / "case.v"
        (tmp / "drain.vlib").write_text(DRAIN.read_text())
        source = (HERE / "duet.vlib").read_text()
        (tmp / "duet.vlib").write_text(source.replace("../../../v/examples/lib/", ""))
        (tmp / "combined.vlib").write_text((HERE / "combined.vlib").read_text())
        for i, j, k in product(range(4), range(4), range(5)):
            src = scenario([10, 0, 12][:i], [31, 32, 4294967295][:j], k)
            traces = []
            for name in ("duet", "combined"):
                case.write_text(src.replace("duet.vlib", name+".vlib"))
                assert "verified steps=" in invoke("check", case)
                traces.append(invoke("trace", case))
            assert traces[0] == traces[1], (src, traces)
        print("80 cancellation and completion cases matched the oracle and both traces.")
        broken = tmp / "lost.vlib"
        broken.write_text((tmp / "duet.vlib").read_text().replace("push a x;", "push a 0;"))
        invoke("check", broken, "--against", tmp / "duet.vlib")
        case.write_text((HERE / "one.v").read_text())
        assert "verified steps=" in invoke("check", case)
        fault = invoke("relink", case, tmp / "duet.vlib", broken,
                       error="expected drops=[[10],[],[20,30]], observed drops=[[0],[],[20,30]]")
        print("Zero restoration rejected by relink. Expected drops" + fault.split("expected drops")[-1])


if __name__ == "__main__":
    main()
