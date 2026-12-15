#!/usr/bin/env python3
"""Monitorização de preços de combustível (DGEG) -> SQLite -> dashboard semanal.

Uso:
  python precos_combustivel.py              # recolhe preços de hoje e atualiza o dashboard
  python precos_combustivel.py --so-dashboard   # só regenera o dashboard a partir da BD
  python precos_combustivel.py --demo       # dados fictícios (BD/HTML separados) para pré-visualizar
"""
import argparse, json, random, sqlite3, sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

PASTA = Path(__file__).parent
API = "https://precoscombustiveis.dgeg.gov.pt/api/PrecoComb/PesquisarPostos"
POR_PAGINA = 1000
# IDs de tipo de combustível da DGEG — confirmar na primeira execução (ver nota no README/resposta)
COMBUSTIVEIS = {2101: "Gasóleo simples", 2105: "Gasóleo especial",
                3201: "Gasolina simples 95", 3205: "Gasolina simples 98"}


def preco(txt):
    return float(str(txt).replace("€", "").replace(",", ".").strip())


def obter_postos(id_comb):
    import requests
    postos, pagina = [], 1
    while pagina <= 100:
        r = requests.get(API, params={"idsTiposComb": id_comb, "qtdPorPagina": POR_PAGINA,
                                      "pagina": pagina}, timeout=60)
        r.raise_for_status()
        lote = r.json().get("resultado") or []
        if not lote:
            break
        postos += lote
        pagina += 1
    return postos


def abrir(db):
    con = sqlite3.connect(db)
    con.execute("""CREATE TABLE IF NOT EXISTS leituras(
        data TEXT, comb TEXT, n_postos INT, media REAL, minimo REAL, maximo REAL,
        PRIMARY KEY(data, comb))""")
    return con


def recolher(con):
    hoje = date.today().isoformat()
    for id_comb, nome in COMBUSTIVEIS.items():
        try:
            valores = [preco(p["Preco"]) for p in obter_postos(id_comb) if p.get("Preco")]
        except Exception as e:  # um combustível a falhar não pára os restantes
            print(f"[ERRO] {nome}: {e}", file=sys.stderr)
            continue
        valores = [v for v in valores if 0.5 < v < 5]  # filtra erros de digitação nos postos
        if not valores:
            print(f"[AVISO] {nome}: sem dados", file=sys.stderr)
            continue
        con.execute("INSERT OR REPLACE INTO leituras VALUES (?,?,?,?,?,?)",
                    (hoje, nome, len(valores), round(sum(valores) / len(valores), 4),
                     min(valores), max(valores)))
        print(f"{nome}: {len(valores)} postos, média {sum(valores)/len(valores):.3f} €")
    con.commit()


def semanal(con):
    grupos = defaultdict(list)
    for d, c, m, mi, ma in con.execute("SELECT data, comb, media, minimo, maximo FROM leituras"):
        ano, sem, _ = date.fromisoformat(d).isocalendar()
        grupos[(f"{ano}-S{sem:02d}", c)].append((m, mi, ma))
    return [{"semana": s, "comb": c, "dias": len(v),
             "media": round(sum(x[0] for x in v) / len(v), 4),
             "min": min(x[1] for x in v), "max": max(x[2] for x in v)}
            for (s, c), v in sorted(grupos.items())]


def gerar_dashboard(con, html):
    dados = {"gerado": datetime.now().strftime("%d/%m/%Y %H:%M"), "semanas": semanal(con)}
    modelo = (PASTA / "dashboard_modelo.html").read_text(encoding="utf-8")
    Path(html).write_text(modelo.replace("__DADOS__", json.dumps(dados, ensure_ascii=False)),
                          encoding="utf-8")
    print(f"Dashboard: {html}")


def demo(con):
    random.seed(7)
    base = {n: b for n, b in zip(COMBUSTIVEIS.values(), (1.95, 2.02, 1.92, 2.08))}
    inicio = date.today() - timedelta(days=84)
    for i in range(85):
        d = (inicio + timedelta(days=i)).isoformat()
        for n in base:
            base[n] += random.uniform(-0.008, 0.01)
            con.execute("INSERT OR REPLACE INTO leituras VALUES (?,?,?,?,?,?)",
                        (d, n, 2900, round(base[n], 4), round(base[n] - 0.15, 3), round(base[n] + 0.22, 3)))
    con.commit()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--so-dashboard", action="store_true")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    if a.demo:
        con = abrir(PASTA / "precos_demo.db")
        demo(con)
        gerar_dashboard(con, PASTA / "dashboard_demo.html")
    else:
        con = abrir(PASTA / "precos.db")
        if not a.so_dashboard:
            recolher(con)
        gerar_dashboard(con, PASTA / "dashboard_combustiveis.html")
