import sys, json, pandas as pd
from rules import *
rows=[]; per_list=sys.argv[2].split(",") if len(sys.argv)>2 else ["busca","validacao"]
names=[n for n in RULES if (len(sys.argv)<2 or sys.argv[1]=="all" or sys.argv[1] in n)]
for n in names:
    tr,b=RULES[n]()
    for sc in ["projeto","realista","sem_custo"]:
        d,t=sim(tr,sc,beta_hedge=b)
        for p in per_list:
            r=dict(regra=n,custo=sc,periodo=p,**stats(d,t,p)); rows.append(r); print(r,flush=True)
pd.DataFrame(rows).to_csv(f"res_{sys.argv[1] if len(sys.argv)>1 else 'all'}.csv",index=False)
