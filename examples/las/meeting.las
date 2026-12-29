from market import market
from centipede import centipede

meeting = together(turns=centipede, trade=market(Seller="Alice", Buyer="Bob"))
