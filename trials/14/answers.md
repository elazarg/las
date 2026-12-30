# Beacon answer key

[Exercise](README.md) · [Rules](beacon.las) · [Executable checks](check.py)

1. Chance selects the safe route with equal probabilities. The scout
   sees the route and chooses either flag. The pilot chooses both a
   forecast and a sailing route. The scout can send the wrong flag.
2. The pilot has an empty view when forecasting. Both choices in the
   block use their owners' earlier views. In the example, before sailing
   the pilot remembers answering East and then seeing a West flag.
3. The forecast is right and the sailing choice is wrong. The scout gets
   zero and the pilot gets one. Only the referee records accuracy.
4. For a fixed pilot view at `sail`, the flag has a unique value and
   each route can still be safe on some legal play. Telling the pilot
   whether the flag was accurate determines the safe route, since there
   are just two. The `knows` claim still holds and `possible` fails.
5. The scout using `guide` always tells the truth. The pilot can forecast
   correctly half the time and sail correctly every time, for **3/2**
   in expectation. The default pilot instead guesses randomly at both
   decisions and earns one. The legal possibilities from question 4
   include the eight plays where the scout sent the other flag. Each of
   those plays has probability zero under `guide`.

## The edit

Remove `simultaneous:` and unindent the two assignments in their original
order. The first choice now finishes its delivery before the next one
starts.

~~~text
flag = choose(Scout, "flag", routes, knows=safe, to=Pilot)
guess = choose(Pilot, "guess", routes)
~~~

Against the truthful scout, the pilot can now follow the flag twice for
**2** points. The default pilot still earns one. Every fixed combination
of safe route, flag, guess and sailing action pays exactly as before.

| Rule | Decision rounds | Pilot views at forecast | Pilot views at sailing | Best pilot payoff |
|---|---:|---:|---:|---:|
| Joint | 2 | 1 | 4 | 3/2 |
| Sequential | 3 | 2 | 4 | 2 |

~~~sh
python3 -m trials.14.check
~~~

The check walks all sixteen histories in both games and verifies the
views, schedules and scores. It evaluates `guide`, computes optimal pilot
replies and tries the extra disclosure. Given an edited file it also
checks the [game contract](../../docs/design.md#what-replacement-preserves)
against the sequential reference. This comparison omits private reports
and the choice of default strategy. Check those directly in the edit.
