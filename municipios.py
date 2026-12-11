"""Gera docs/dados/municipios.json: os 5.570 municípios do IBGE com UF e ponto central (centroide da área).

Roda uma vez (e de novo só se o IBGE mudar algo). A página usa este arquivo para a busca por cidade e raio.
Uso: python municipios.py
"""
import json, sys, urllib.request
from pathlib import Path

IBGE = "https://servicodados.ibge.gov.br/api"
SAIDA = Path(__file__).parent / "docs" / "dados" / "municipios.json"
UA = {"User-Agent": "radar-vagas-medicas/1.0"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
        return json.loads(r.read())


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    out = []
    for e in sorted(get(f"{IBGE}/v1/localidades/estados"), key=lambda e: e["sigla"]):
        nomes = {str(m["id"]): m["nome"] for m in get(f"{IBGE}/v1/localidades/estados/{e['id']}/municipios")}
        for m in get(f"{IBGE}/v3/malhas/estados/{e['id']}/metadados?intrarregiao=municipio"):
            c = m.get("centroide") or {}
            if m["id"] in nomes and "longitude" in c:
                out.append([m["id"], nomes[m["id"]], e["sigla"], round(c["latitude"], 4), round(c["longitude"], 4)])
        print(e["sigla"], sum(1 for x in out if x[2] == e["sigla"]))
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(json.dumps({"campos": ["ibge", "nome", "uf", "lat", "lon"], "municipios": out}, ensure_ascii=False,
                                separators=(",", ":")), encoding="utf-8")
    print(f"{len(out)} municípios -> {SAIDA}")


if __name__ == "__main__":
    main()
