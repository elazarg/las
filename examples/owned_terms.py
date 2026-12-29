"""Game scripts expressed as player-owned and nature-owned binders."""

from examples.common import Examples
from las.owned import script


ODDS = """
(independent (e $even bit 0 1) (o $odd bit 0 1))
(fact (tuple $even $odd) bits (tuple $e $o))
(let score (if (eq $e $o) 1 -1))
(reward $even points $score)
(reward $odd points (neg $score))
(return (tuple $e $o))
"""

MARKET = """
(weighted quality quality (Low 1 2) (High 1 2))
(fact (tuple Seller) quality $quality)
(owned claim Seller claim Low High)
(fact (tuple Buyer) claim $claim)
(owned answer Buyer buy Pass Buy)
(when (eq $answer Buy)
    (transfer Coin Buyer Seller 1)
    (transfer Lot Seller Buyer 1))
(return (tuple $quality $claim $answer))
"""

AUCTION = """
(nature va valueA 1 2)
(fact (tuple A) value $va)
(nature vb valueB 1 2)
(fact (tuple B) value $vb)
(independent (a A bid 0 1 2) (b B bid 0 1 2))
(let winner (if (ge $a $b) A B))
(let price (min $a $b))
(transfer Coin $winner Seller $price)
(transfer Lot Seller $winner 1)
(fact (tuple A B Seller) sold (tuple $winner $price))
(return (tuple $va $vb $winner $price))
"""


QUOTA = """
(let left 1)
(for player (tuple A B A)
    (owned taken $player take (range 0 $left))
    (fact (tuple A B) take (tuple $player $taken))
    (reward $player points $taken)
    (let left (sub $left $taken)))
(return $left)
"""

EXAMPLES = Examples(lambda even, odd: script(ODDS, even=even, odd=odd),
                    lambda: script(MARKET), lambda: script(AUCTION), lambda: script(QUOTA))
