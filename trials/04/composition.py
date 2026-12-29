"""Two ways to call the same library, with an optional second pending decision."""

from dataclasses import dataclass

from las import staged
from las.kernel import Domain, InvalidGame, Request, Step, bind
from las.procedural import build


CHAIR = "Chair"
APPROVE = Request(CHAIR, "approve", Domain(bool, (True, False)))


def run(program):
    """Bridge an unscoped kernel program back into a generator caller."""
    while isinstance(program, Step):
        if program.scope is not None:
            raise InvalidGame("cannot erase an isolated branch scope")
        program = program.resume((yield program.effect))
    return program.value


@dataclass(frozen=True)
class Protocol:
    separate: bool
    chair: bool = False

    def __call__(self, *requests, open_in, audience, allow=None):
        audience = tuple(audience) + ((CHAIR,) if self.chair else ())

        def collect():
            approval = None
            if self.chair:
                approval = yield from staged.commit(APPROVE, audience=audience)
            submissions = yield from staged.commit(*requests, audience=audience)
            return approval, submissions

        def resolve(pair):
            approval, submissions = pair
            if approval is not None:
                decision = yield from approval.open_in((CHAIR,))
                if decision[CHAIR] is not True:
                    yield from submissions.cancel()
                    return None
            return (yield from submissions.open_in(open_in, allow=allow))

        if self.separate:
            return (yield from run(bind(build(collect)(), build(resolve))))
        pair = yield from collect()
        return (yield from resolve(pair))
