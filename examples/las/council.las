from privacy import privacy
from election import election

council = together(query=privacy, vote=election(V1="Owner", V2="Querier"))
