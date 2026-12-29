"""Versão do site para quem compra passagem testar (docs/teste/index.html).

Usa os mesmos dados do site principal, com três diferenças: a pessoa consulta a própria viagem
(rota e mês), diz se compraria cada achado e manda a opinião pelo WhatsApp.
O nome de quem testa vai no fim do link (ex.: /teste/#Ana) e não fica gravado no repositório.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

from . import deteccao, historico, observacoes, site
from .conferencia import link_google_flights
from .config import PASTA_SITE

ARQUIVO = PASTA_SITE / "teste" / "index.html"
MODELO = Path(__file__).with_name("comprador.html")


def montar_viagem(chave, orig, dest, regras, busca, hoje, dias_memoria=10):
    """Preços vistos nos últimos dias em uma rota e o preço normal dela, com as mesmas regras da detecção."""
    memoria = observacoes.carregar(chave)
    limite = hoje - timedelta(days=dias_memoria)
    memoria = {k: v for k, v in memoria.items() if datetime.fromisoformat(v["visto_em"]).date() >= limite}
    vals = deteccao.validos(observacoes.como_bilhetes(memoria), busca, hoje)
    por_mes = {}
    for b in vals:
        por_mes.setdefault(b["ida"][:7], []).append(b["preco"])

    dias = regras["dias_historico"]
    normal, normal_mes = None, {}
    if len(vals) >= regras["amostra_minima"]:
        normal = deteccao.preco_normal([b["preco"] for b in vals], historico.medianas_recentes(chave, dias, hoje))
        for mes, precos in por_mes.items():
            if len(precos) >= regras.get("amostra_minima_mes", 6):
                medianas = historico.medianas_recentes(deteccao.chave_mes(chave, mes), dias, hoje)
                normal_mes[mes] = deteccao.preco_normal(precos, medianas)
    return {
        "normal": normal,
        "normal_mes": normal_mes,
        "link": link_google_flights(orig.get("busca", orig["codigo"]), dest.get("busca", dest["codigo"]), "{ida}", "{volta}"),
        "datas": [[b["ida"], b["volta"], b["preco"], memoria[f"{b['ida']}|{b['volta']}"]["visto_em"]]
                  for b in sorted(vals, key=lambda b: (b["preco"], b["ida"]))],
    }


def montar_dados(estado, status_rotas, config, indice, gerado_em):
    base = site.montar_dados(estado, status_rotas, config, indice, gerado_em)
    for a in base["achados"]:
        a["duracao_min"] = estado["ativos"][a["id"]].get("duracao_min")
    regras, busca, hoje = config["regras"], config["busca"], gerado_em.date()
    viagens = {}
    for orig in config["origens"]:
        for dest in config["destinos"]:
            chave = f"{orig['codigo']}-{dest['codigo']}"
            viagens[chave] = montar_viagem(chave, orig, dest, regras, busca, hoje, regras.get("dias_memoria", 10))
    return {"gerado_em": base["gerado_em"], "achados": base["achados"], "origens": base["origens"],
            "destinos": base["destinos"], "viagens": viagens}


def gerar(estado, status_rotas, config, indice, gerado_em, destino=None):
    dados = montar_dados(estado, status_rotas, config, indice, gerado_em)
    destino = Path(destino) if destino else ARQUIVO
    destino.parent.mkdir(parents=True, exist_ok=True)
    json_seguro = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    destino.write_text(MODELO.read_text(encoding="utf-8").replace("__DADOS__", json_seguro), encoding="utf-8")
    return destino
