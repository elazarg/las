"""Load the benchmarks written in the standalone statement grammar."""

from pathlib import Path

from examples.common import A, B, BID, BIT, BUYER, CLAIM, COIN, LOT, SALE, SELLER, Examples
from las.statements import compile_procedures


SOURCE = Path(__file__).with_name("benchmarks.game")
CONSTANTS = {
    "A": A, "B": B, "BID": BID, "BIT": BIT, "Buyer": BUYER, "CLAIM": CLAIM,
    "Coin": COIN, "Lot": LOT, "QUALITIES": CLAIM.values, "SALE": SALE, "Seller": SELLER,
}

EXAMPLES = Examples(**compile_procedures(SOURCE.read_text(encoding="utf-8"), CONSTANTS))
