# Read a game, change one rule

[Beacon](beacon.las) is a short reading exercise for someone meeting LAS
for the first time. This page and the program are the handout. There are
no participant results. The [answer key](answers.md) is separate.

## First reading

Read the program without running it. One of two routes is safe.
The scout sends a flag. The pilot makes a forecast and sails.
Before looking at the `strategy` definition, answer the following.

1. Who decides which route is safe, which flag to send and which way
   to sail? Could the flag be wrong?
2. Suppose East is safe, the flag says West and the pilot guesses East.
   What does the pilot know at the forecast? List what the pilot has
   seen or done by the time they must sail.
3. If the pilot then sails West, how much does each player get?
   Who can read the accuracy report?
4. What do `knows` and `possible` say about the choice of sailing route?
   Would those two claims still hold if the accuracy report were sent to
   the pilot with `show(Pilot, "accurate", flag == safe)`?

Now read `guide`. It supplies a policy for each role. `mix(menu)`
picks uniformly. `last(view, label)` retrieves the last value under a
label in that player's own history.

5. With the scout following `guide`, what is the highest average
   payoff the pilot can get by changing their own policy? Does this assumption about
   the scout change your answer to question 4?

When a prediction depends on a line of code, mark that line. Write down
any other reading that would have changed your answer.

## One edit

Copy `beacon.las` into a separate file. Keep the game name `beacon`.
Let the pilot see the flag before forecasting. Keep both pilot
decisions, all possible flags, the scoring rule and the private report.
Predict the best pilot payoff now. Check the edit from the LAS root,
using the path to your copy in the final command.

~~~sh
./bin/las views trials/14/beacon.las --player Pilot
./bin/las analyze trials/14/beacon.las --strategy guide
python3 -m trials.14.check edited.las
~~~

## Using the exercise with a reader

Give them the source and questions first. Keep the first predictions
separate from any corrections after running commands or consulting the
[guide](../../docs/las.md). Record where a reader needed a definition,
what they thought the alternative interpretation meant and which edit
they tried. The arithmetic in question 5 can be evaluated separately
from whether they identified the available actions and information.

One exercise can expose a misunderstanding. A general claim about
readability needs evidence from independent readers and further games.
