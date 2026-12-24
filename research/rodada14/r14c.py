import numpy as np, pandas as pd
import xs
from xs import C,R,universe,bt
def stat(p,a,b):
    x=p[(p.index>=pd.Timestamp(a,tz="UTC"))&(p.index<pd.Timestamp(b,tz="UTC"))]; eq=(1+x).cumprod()
    return dict(ret_ano=round((eq.iloc[-1]**(365/len(x))-1)*100,1),sharpe=round(x.mean()/x.std()*np.sqrt(365),2),queda=round((eq/eq.cummax()-1).min()*100,1))
lr=np.log(C).diff()
SK={n:lr.rolling(n,min_periods=int(n*0.8)).skew() for n in (180,365)}
def ls(score_fn,N=30,q=0.2,long_only=False,top=5):
    def f(d,cur):
        U=universe(d,N)
        if len(U)<10: return None
        m=score_fn(d,U).dropna()
        if len(m)<10: return None
        s=m.sort_values()
        if long_only: return pd.Series(1/top,index=s.index[:top])
        k=max(1,int(len(s)*q))
        return pd.concat([pd.Series(0.5/k,index=s.index[:k]),pd.Series(-0.5/k,index=s.index[-k:])])
    return f
rules={
 "SK180":(ls(lambda d,U: SK[180].loc[d,U]),0.001,True),
 "SK365":(ls(lambda d,U: SK[365].loc[d,U]),0.001,True),
 "SK365-long":(ls(lambda d,U: SK[365].loc[d,U],long_only=True),0.00175,False),
 "XSMR180":(ls(lambda d,U: C.loc[d,U]/C.shift(180).loc[d,U]-1),0.001,True),
}
for k,(f,c,fu) in rules.items():
    p,W=bt(f,cost=c,funding=fu)
    print(k,"busca",stat(p,"2021-02-01","2024-01-01"),"val",stat(p,"2024-01-01","2025-01-01"))
