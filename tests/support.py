from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent, indent
from unittest import TestCase

from las import api, audit
from las.kernel import InvalidGame


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
LIB = EXAMPLES / "library"
OLD = EXAMPLES / "las"


class Case(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def file(self, name, source):
        path = self.root / (name + ".las")
        path.write_text(dedent(source), encoding="utf-8")
        return path

    def load(self, source):
        return api.entry(self.file("test", source))

    def table(self, body, prefix="", *, roles="A, B", funds=""):
        code = (dedent(prefix) + f"\n@game({roles})\n" + funds + "\ndef test():\n"
                + indent(dedent(body).strip(), "    ") + "\n")
        return self.load(code)

    def game(self, body, prefix="", **kwargs):
        return self.table(body, prefix, **kwargs).game

    def reject(self, body, reason, prefix="", **kwargs):
        with self.assertRaisesRegex(InvalidGame, reason):
            audit.check(self.game(body, prefix, **kwargs))
