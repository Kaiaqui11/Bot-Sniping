import zipfile,glob,pandas as pd,numpy as np,trend as T
fs=[]
for f in sorted(glob.glob("zip/PAXGUSDT/*.zip")):
    with zipfile.ZipFile(f) as z: d=pd.read_csv(z.open(z.namelist()[0]),header=None)
    if not str(d.iloc[0,0]).isdigit(): d=d.iloc[1:]
    d=d.astype(float); fs.append(d)
d=pd.concat(fs); t=d[0].values; d.index=pd.to_datetime(np.where(t>1e14,t/1000,t),unit="ms",utc=True)
C=d[[4]].rename(columns={4:"PAXG"}); H=d[2]; L=d[3]
PER={"busca":("2021-02-01","2024-01-01"),"validacao":("2024-01-01","2025-01-01")}
for rule in ["M1"]:
    dr,w=T.run(C,rule,True,0.00175,0,0,365)
    for p,(a,b) in PER.items(): print("PAXG EWMAC8/32 long",p,T.st(dr,a,b,365))
# rompimento 20d / saida minima 10d, posicao 100% do capital alocado ao ouro
c=C.PAXG; hh=H.rolling(20).max().shift(1); ll=L.rolling(10).min().shift(1)
pos=np.zeros(len(c))
for i in range(1,len(c)):
    pos[i]=pos[i-1]
    if pos[i-1]==0 and c.iloc[i]>hh.iloc[i]: pos[i]=1
    elif pos[i-1]==1 and c.iloc[i]<ll.iloc[i]: pos[i]=0
pos=pd.Series(pos,index=c.index); r=c.pct_change().fillna(0)
dr=pos.shift(1).fillna(0)*r-(pos.diff().abs().fillna(0))*0.00175
bh=r
for p,(a,b) in PER.items(): print("PAXG ROMP20/10 long",p,T.st(dr,a,b,365),"| B&H",T.st(bh,a,b,365))
