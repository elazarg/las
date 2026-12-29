def unanimous(first, second, proposal):
    yes_no = (True, False)
    a, b = collect(request(first, proposal, yes_no),
                   request(second, proposal, yes_no))
    passed = a and b
    show((first, second), "passed", passed)
    return passed


def sealed(requests, order):
    pending = commit(requests, order)
    return open_in(pending, order)
