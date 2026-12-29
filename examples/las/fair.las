from auction import auction
from market import market

fair = together(sale=auction, trade=market(Seller="A", Buyer="B"))
