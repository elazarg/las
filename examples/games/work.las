# The same work and payment dates, valued by two different workers.
form jobs(Worker):
    job = choose(Worker, "job", ("Quick", "Slow"))
    reward(Worker, "earnings", -1)
    if job == "Quick":
        tick()
        reward(Worker, "earnings", 4)
    else:
        tick(2)
        reward(Worker, "earnings", 7)
    return job


def total(job):
    return scores("earnings")


def discounted(job):
    return scores("earnings", discount=1 / 2)


work = value(jobs, total)
impatient = value(jobs, discounted)
