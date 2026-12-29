from turns import first_take

# Applicants consent to being selected. Only the winner takes the seat.
def lottery(candidates, terms):
    a, b = candidates
    show(candidates, "terms", terms)
    choices = ("Apply", "Pass")
    x, y = collect(request(a, "apply", choices), request(b, "apply", choices))
    if x == "Apply" and y == "Apply":
        return draw("tie", candidates)
    if x == "Apply":
        return a
    return b if y == "Apply" else None


def queue(candidates, terms):
    a, b = candidates
    show(candidates, "terms", terms)
    return first_take(((a, a), (b, b)), candidates, None)


def invite_one(candidates, terms):
    show(candidates, "terms", terms)
    invited = draw("invite", candidates)
    show(candidates, "invited", invited)
    consent = choose(invited, "apply", ("Apply", "Pass"))
    return invited if consent == "Apply" else None
