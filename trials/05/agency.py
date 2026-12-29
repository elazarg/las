"""A policy for who controls the last decision and what the agent learns."""

from las.kernel import Show
from las.rights import grant


AGENT = "Agent"


def decide(request, mode, *, briefing):
    right = yield from grant(request)
    if mode != "principal":
        right = yield from right.delegate(AGENT)
        if mode == "briefed":
            yield Show((AGENT,), "briefing", briefing)
        elif mode != "blind":
            raise ValueError(mode)
    return (yield from right.exercise())
