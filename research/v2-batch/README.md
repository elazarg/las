# V2 paired bookings and a later write

Run `python3 research/v2-batch/replay.py` from LAS with the sibling V2
executable already built. An optional argument selects a different V2
binary. The script copies the checker and programs to a temporary directory
for each replay. The tested binary digest is in [results.txt](results.txt).

This development experiment builds on the LAS paired-ticket example and
V2's own paired booking. I chose the continuation after reading V2's
documentation. The width sweep tests predictions made after the first
three-record, two-offset run. It is not an independent held-out trial.

## What does a library client get to assume?

[ticket.vlib](ticket.vlib) privately owns one pending reservation.
[records.vlib](records.vlib) and [offsets.vlib](offsets.vlib) both seal
a pair of imported tickets as one Batch. A client may publish or abandon
the whole batch. [An external attempt to open it](private-rejected.vlib)
fails. The procedure signatures and resource ceilings match in both
directions. The providers differ only in which reservation goes first.

The client starts with two empty arrays costing one header cell each.
A complete booking needs three record slots and two offset slots.
Failure cancels any successful reservation. Cancellation restores the
initialized contents and keeps the allocation. Both providers agree on
all dropped arrays for every pool size from two cells up for each of two
clients, [publish](publish.v2) and [abandon](release.v2). This statement
covers those two closed programs. It says nothing about later operations
while the arrays are still alive.

## When an extra cell prevents delivery

[Retry](retry.v2) abandons any complete booking and then asks for just
the two offset slots. The 24-step allowance covers all sizes from two
cells up, for both providers. Each entry gives the final offset contents.
The record array is always empty.

| Pool cells | Records first | Offsets first | Drop records before retry, either provider |
|---|---|---|---|
| 2 | [] | [] | [] |
| 3 | [] | [] | [8,8] |
| 4 | [8,8] | [8,8] | [8,8] |
| 5–6 | [] | [8,8] | [8,8] |
| 7 and up | [8,8] | [8,8] | [8,8] |

At four cells the three-record reservation fails outright, leaving two
free cells for offsets. At five and six it succeeds and the offsets fail.
Cancellation leaves three cells inside the empty record array. The
offsets still cannot grow. At seven both reservations succeed and
cancellation leaves both allocations available for reuse.

[The offsets-first client](retry-offsets.v2) promises delivery from
four cells up. V2 accepts its provider replacement in isolation and rejects
the relinked client at five cells. [Moving one drop](early.v2) lets the
checker prove delivery from three cells up with either implementation.

Run the following from this directory to inspect the example. The last
command deliberately fails.

~~~sh
v2=../../../v/greenfield/.lake/build/bin/v2
"$v2" check records.vlib --against offsets.vlib
"$v2" compare release.v2 release-offsets.v2 2
"$v2" explore retry.v2 2
"$v2" trace retry.v2 24 5 2
"$v2" require early.v2 24 2 --drops - 8,8
"$v2" relink retry-offsets.v2 offsets.vlib records.vlib
~~~

## Prediction and check

Let a and b be the record and offset widths. For positive b the minimum
threshold for delivery at every larger size is 2+a+b with records first,
2+b with offsets first, and max(2,1+b) after dropping records early.
For b=0 the expected offset array is empty so two headers suffice.
When both widths are positive, the first difference occurs at
2+max(a,b) cells. [The replay](replay.py) checks all width pairs from
zero through three under an ample 100-step allowance. Each comparison
covers all pool sizes from two up for that closed client. The sweep
checks the proposed formulas for these 16 pairs only.

V2's named programs verify exact delivery of each instantiated client.
The width sweep generates fresh closed clients. A source-level contract
for an arbitrary live Batch's two guaranteed widths would let a caller
establish the retry bound directly from the library's exported promises.
