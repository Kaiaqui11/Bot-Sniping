"""Rodada 6b: VENDER moedas recem-listadas no Spot da Binance, pelo perpetuo USDT-M (venda liberada pelo usuario).

Achado da rodada 6 (so periodo de busca, 215 listagens de fev/2021 a dez/2023): do fechamento do 1o dia ate o
dia 8, mediana -13%; ate o dia 91, mediana -40%; so 23% a 27% sobem. Hipotese: excesso de entusiasmo na listagem e
desbloqueio de tokens (parecido com o desempenho fraco de IPOs no longo prazo, Ritter 1991).

Regra: no fechamento do dia d da listagem Spot, se o perpetuo ja existe, vende o equivalente a 1/10 do patrimonio
(no maximo 10 vendas abertas ao mesmo tempo, soma <= 100%, sem alavancagem). Recompra apos H dias ou se o preco
de fechamento subir s% acima da entrada (stop). Funding real: vendido recebe quando a taxa e positiva.
Custo por lado: 0,045% de taxa (BNB) + 0,15% de meio spread e deslizamento (moedas novas e pouco liquidas) = 0,195%.
Protocolo e criterio identicos ao da rodada 6 (busca 2021-02..2023, validacao 2024, teste 2025-26 uma vez).

Uso: python rodada6b_listagem.py PASTA_SPOT_1D PASTA_FUT_1D PASTA_FUNDING saida.csv [--abrir-teste N1,N2]
"""
import sys, os, csv
import numpy as np
import rodada6 as R

CUSTO = 0.00195


def main():
    sp = R.Painel(sys.argv[1]); fu = R.Painel(sys.argv[2]); pf = sys.argv[3]; saida = sys.argv[4]
    abrir = sys.argv[6].split(",") if len(sys.argv) > 6 and sys.argv[5] == "--abrir-teste" else []
    # para VENDAS, saltos de alta nao podem ser zerados (isso favoreceria a regra): recalcula sem o filtro
    r = np.zeros_like(fu.c); r[1:] = fu.c[1:] / fu.c[:-1] - 1
    r[~np.isfinite(r)] = 0; r[~fu.listado] = 0; fu.r = r
    print("perpetuos", fu.K, "dias com alta > 200%:", int((r > 2).sum()), flush=True)
    # funding diario por perpetuo
    FD = np.zeros((fu.T, fu.K))
    for k, s in enumerate(fu.syms):
        fn = f"{pf}/{s}_funding.csv"
        if not os.path.exists(fn): continue
        for ln in open(fn):
            t, v = ln.split(","); i = int((np.datetime64(int(t), "ms").astype("datetime64[D]") - R.T0D).astype(int))
            if 0 <= i < fu.T: FD[i, k] += float(v)
    kidx = {s: k for k, s in enumerate(fu.syms)}
    nov = [(sp.syms[k], sp.first[k]) for k in np.flatnonzero(sp.first >= R.D("2021-01-15")) if sp.syms[k] in kidx]
    print("listagens com perpetuo", len(nov), flush=True)

    def simular(d, H, stop, a, b, slots=10):
        abertos = {}  # k -> (dia_saida, preco_entrada)
        eqr = np.empty(b - a); ntr = 0; tot = 0.0
        ev = {}
        for s, f in nov:
            ev.setdefault(f + d - 1, []).append(kidx[s])
        w = np.zeros(fu.K)
        for t in range(a, b):
            # resultado do dia t para as vendas abertas (pesos negativos)
            pr = float(w @ fu.r[t]) - float(w @ FD[t])  # vendido (w<0): ganha quando cai e recebe funding > 0
            g = 1 + pr
            w = w * (1 + fu.r[t]) / g if g > 0 else w * 0
            cst = 0.0
            # saidas: prazo, stop, deslistagem
            for k in list(abertos):
                sai, pe = abertos[k]
                px = fu.c[t, k]
                if t >= sai or not fu.listado[t, k] or (np.isfinite(px) and px >= pe * (1 + stop)):
                    cst += CUSTO * abs(w[k]); w[k] = 0; del abertos[k]; ntr += 1
            for k in ev.get(t, []):
                if len(abertos) >= slots or k in abertos: continue
                if not fu.listado[t, k] or not np.isfinite(fu.c[t, k]): continue
                abertos[k] = (t + H, fu.c[t, k]); w[k] = -1 / slots; cst += CUSTO / slots; ntr += 1
            tot += cst; eqr[t - a] = (1 + pr) * (1 - cst) - 1
        return eqr, ntr, tot

    rows = []
    for d, H, stop in ((1, 7, 1.0), (1, 30, 1.0), (1, 90, 1.0), (8, 30, 1.0), (1, 30, 0.5)):
        nome = f"VENDE-LISTAGEM-dia{d}-{H}d-stop{int(stop*100)}%"; linha = dict(variante=nome)
        for per, a, b in R.PER:
            if per == "teste" and nome not in abrir: continue
            r, ntr, cst = simular(d, H, stop, a, b)
            for k_, v_ in R.metricas(r, ntr, cst, b - a).items(): linha[f"{per}_{k_}"] = round(float(v_), 4)
            rb, _, _ = R.sim(sp, R.cesta(sp, R.faixa(sp, "pequenas"), a), a, b, 0.0, buf=0.0)
            mb = R.metricas(rb, 0, 0, b - a)
            linha[f"{per}_bh_sharpe"] = round(mb["sharpe"], 4); linha[f"{per}_bh_ret"] = round(mb["ret_anual"], 4)
        b_ok = linha["busca_ret_anual"] > 0 and linha["busca_sharpe"] >= 1.0 and linha["busca_sharpe"] > linha["busca_bh_sharpe"]
        v_ok = linha["validacao_ret_anual"] > 0 and linha["validacao_sharpe"] >= 0.5
        linha["passa_busca"] = bool(b_ok); linha["passa_validacao"] = bool(b_ok and v_ok)
        rows.append(linha); print(nome, {k: v for k, v in linha.items() if k != "variante"}, flush=True)
    with open(saida, "w", newline="") as f:
        ks = sorted({k for r in rows for k in r}, key=lambda k: (k != "variante", k))
        wr = csv.DictWriter(f, ks); wr.writeheader(); wr.writerows(rows)


if __name__ == "__main__":
    main()
