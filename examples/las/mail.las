from signals import respond

@game(First, Second)
def mail():
    world = draw("delivery", ("Neither", "First", "Both"))
    a = "Quiet" if world == "Neither" else "Message"
    b = "Message" if world == "Both" else "Quiet"
    x, y = simultaneous(respond(First, a), respond(Second, b))
    reward = 1 if world != "Neither" and x == "Go" and y == "Go" else -2
    return payoff(First=0 if x == "Stay" else reward,
                  Second=0 if y == "Stay" else reward)
