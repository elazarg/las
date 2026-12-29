"""A reusable interaction. The caller decides the consequences of the vote."""

from las.kernel import Domain, Request, Round, Show


YES_NO = Domain(bool, (True, False))


def unanimous(voters, proposal, *, audience):
    requests = tuple(Request(v, proposal, YES_NO) for v in voters)
    votes = yield Round(requests)
    passed = all(votes)
    yield Show(audience, "unanimous", passed)
    return passed
