"""Coleta diária do Radar de Vagas Médicas (Brasil inteiro). Roda no GitHub Actions e grava docs/dados/vagas.json.

Fontes (todas públicas, sem login e sem contornar bloqueio de robô):
- PCI Concursos: listas por cargo de médico (o país todo) + páginas regionais, que trazem UF e período de inscrição.
  Só entra concurso com inscrição aberta ou sem prazo identificado. Marcado [AGREGADOR].
- Querido Diário (Open Knowledge Brasil): busca "médico" no texto dos diários oficiais municipais dos últimos dias,
  com os filtros do radar (médico como cargo, ato de seleção perto, sem licitação nem relatório).
  Marcado [PORTAL OFICIAL via Querido Diário]. Fica 30 dias na página.
- Mais Médicos: publicações do programa no site do Ministério da Saúde. Marcado [PORTAL OFICIAL].

O que a coleta NÃO faz: ler o edital. Generalista/especialidade vem do nome do cargo e é [INFERÊNCIA]; quem decide se
dá para se inscrever é o item de requisitos do edital.

Uso: python coletor.py
"""
import datetime, hashlib, html, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

from filtros import ENCERRADO, GENERALISTA, sem_acento, tipo_cargo, trecho_de_vaga_aberta, trechos

BASE = Path(__file__).parent
DADOS = BASE / "docs" / "dados"
SAIDA = DADOS / "vagas.json"
HOJE = datetime.date.today()
UA = {"User-Agent": "Mozilla/5.0 (compatible; radar-vagas-medicas/1.0; coleta diaria de vagas publicas)"}
PCI = "https://www.pciconcursos.com.br"
CARGOS = ["medico", "medico-clinico-geral", "medico-plantonista", "medico-generalista", "medico-da-familia",
          "medico-de-saude-da-familia"]
REGIOES = ["sudeste", "sul", "norte", "nordeste", "centrooeste", "nacional"]
MESES = {m: i for i, m in enumerate(["janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto",
                                     "setembro", "outubro", "novembro", "dezembro"], 1)}


def get(url, tentativas=3, timeout=60):
    erro = None
    for t in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception as e:  # rede instável: tenta de novo com calma
            erro = e
            time.sleep(3 * (t + 1))
    raise erro


def limpo(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


# ---------- municípios ----------
def carregar_municipios():
    dados = json.loads((DADOS / "municipios.json").read_text(encoding="utf-8"))["municipios"]
    por_uf = {}
    for ibge, nome, uf, lat, lon in dados:
        por_uf.setdefault(uf, []).append((sem_acento(nome), ibge, nome))
    for uf in por_uf:  # nome mais longo primeiro: "Santa Cruz do Rio Pardo" antes de "Rio Pardo"
        por_uf[uf].sort(key=lambda x: -len(x[0]))
    return por_uf


def achar_municipio(texto, uf, por_uf):
    """Município citado no nome do órgão/título (ex.: 'Prefeitura de Itu - SP'). [INFERÊNCIA]"""
    alvo = " " + re.sub(r"[^a-z0-9]+", " ", sem_acento(texto)) + " "
    for chave, ibge, nome in por_uf.get(uf, []):
        if len(chave) < 4 and not re.search(rf"(prefeitura|camara|municipio)( municipal)? d[eoa]s? {re.escape(chave)} ", alvo):
            continue  # nomes curtos (Uru, Ipê) só valem logo depois de "Prefeitura de"
        if f" {re.sub(r'[^a-z0-9]+', ' ', chave)} " in alvo:
            return ibge, nome
    return None, None


# ---------- PCI ----------
def pci_cargos():
    """{url da notícia: {orgao, titulo, cargos: set}} das listas por cargo de médico (país inteiro)."""
    out = {}
    for c in CARGOS:
        try:
            doc = get(f"{PCI}/cargos/{c}")
        except Exception as e:
            print(f"  PCI cargo {c}: falhou ({type(e).__name__})")
            continue
        atual = None
        for d, itens in re.findall(r'<ul class="link-d">(.*?)</ul><ul class="link-i">(.*?)</ul>', doc, re.S):
            m = re.search(r'href="([^"]+)"\s+title="([^"]*)"[^>]*>([^<]+)', d)
            if m:
                atual = m.group(1)
                out.setdefault(atual, {"orgao": limpo(m.group(3)), "titulo": limpo(m.group(2)), "cargos": set()})
            if atual:
                for cargo in re.findall(r'title="Concursos para ([^"]+)"', itens):
                    out[atual]["cargos"].add(limpo(cargo))
        time.sleep(1)
    return out


def pci_regioes():
    """{url da notícia: {uf, resumo, periodo}} das páginas regionais (trazem o período de inscrição)."""
    out = {}
    for r in REGIOES:
        try:
            doc = get(f"{PCI}/concursos/{r}/")
        except Exception as e:
            print(f"  PCI {r}: falhou ({type(e).__name__})")
            continue
        for bloco in re.findall(r'<div class="na"[^>]*data-url="([^"]+)"(.*?)<div class="clear">', doc, re.S):
            url, corpo = bloco
            uf = re.search(r'<div class="cc">([^<]*)</div>', corpo)
            cd = re.search(r'<div class="cd">(.*?)</div>', corpo, re.S)
            ce = re.search(r'<div class="ce">(.*?)</div>', corpo, re.S)
            out[url] = {"uf": limpo(uf.group(1)) if uf else "", "resumo": limpo(cd.group(1)) if cd else "",
                        "periodo": limpo(ce.group(1)) if ce else ""}
        time.sleep(1)
    return out


def datas(texto):
    out = []
    for d, m, a in re.findall(r"\b(\d{1,2})/(\d{1,2})/(20\d{2})\b", texto):
        try:
            out.append(datetime.date(int(a), int(m), int(d)))
        except ValueError:
            pass
    for d, mes, a in re.findall(r"\b(\d{1,2})(?:º)? de ([a-zç]+) de (20\d{2})\b", sem_acento(texto)):
        if mes in MESES:
            try:
                out.append(datetime.date(int(a), MESES[mes], int(d)))
            except ValueError:
                pass
    return out


def prazo_da_noticia(url):
    """Sem período na lista regional: procura 'inscrições ... até <data>' no texto da notícia (do próprio PCI)."""
    try:
        texto = limpo(get(url))
    except Exception:
        return None
    m = re.search(r"inscri[çc][õo]es.{0,250}", texto, re.I)
    ds = datas(m.group(0)) if m else []
    return max(ds) if ds else None


def coletar_pci(por_uf):
    cargos, regioes = pci_cargos(), pci_regioes()
    vagas = []
    for url, info in cargos.items():
        tipos = [(c, tipo_cargo(c)) for c in sorted(info["cargos"])]
        tipos = [(c, t) for c, t in tipos if t]
        if not tipos:
            continue  # só professor de medicina, veterinário etc.
        reg = regioes.get(url, {})
        uf = reg.get("uf") or (re.search(r"- ([A-Z]{2})\s*$", info["orgao"]) or re.search(r"- ([A-Z]{2})\b", info["titulo"]) or [None, ""])[1]
        fim = max(datas(reg.get("periodo", "")), default=None)
        if not reg.get("periodo"):
            fim = prazo_da_noticia(url)
            time.sleep(1)
        if fim and fim < HOJE:
            continue  # inscrição encerrada: não aparece
        if ENCERRADO.search(info["titulo"]):
            continue
        ibge, municipio = achar_municipio(f"{info['orgao']} {info['titulo']}", uf, por_uf)
        vagas.append({
            "id": "pci:" + url.rsplit("/", 1)[-1], "fonte": "PCI Concursos", "tag": "[AGREGADOR]",
            "orgao": info["orgao"], "titulo": info["titulo"], "url": url, "uf": uf,
            "municipio": municipio, "ibge": ibge, "abrangencia": "municipio" if ibge else "estado",
            "cargos": [{"nome": c, "tipo": t} for c, t in tipos],
            "tem_generalista": any(t == "generalista" for _, t in tipos),
            "resumo": reg.get("resumo", ""), "periodo": reg.get("periodo", ""),
            "inscricao_fim": fim.isoformat() if fim else None,
        })
    print(f"  PCI: {len(cargos)} concursos com cargo de médico; {len(vagas)} com inscrição aberta ou sem prazo achado")
    return vagas


# ---------- Querido Diário ----------
def coletar_querido(dias=4):
    desde = (HOJE - datetime.timedelta(days=dias)).isoformat()
    out, offset, total = [], 0, None
    while total is None or offset < min(total, 1000):
        q = urllib.parse.urlencode({"querystring": "médico | médica | plantonista", "published_since": desde,
                                    "excerpt_size": 700, "number_of_excerpts": 10, "size": 100, "offset": offset,
                                    "sort_by": "descending_date"})
        try:
            res = json.loads(get(f"https://queridodiario.ok.org.br/api/gazettes?{q}", timeout=90))
        except Exception as e:
            print(f"  Querido Diário: falhou ({type(e).__name__} {getattr(e, 'code', '')})")
            break
        total = res.get("total_gazettes", 0)
        gs = res.get("gazettes", [])
        if not gs:
            break
        for g in gs:
            bons = list(dict.fromkeys(t for e in g.get("excerpts", []) for t in trechos(e) if trecho_de_vaga_aberta(t)))[:5]
            if bons:
                out.append({
                    "id": f"qd:{g['territory_id']}:{g['date']}:{hashlib.md5(g.get('url', '').encode()).hexdigest()[:10]}",
                    "fonte": "Querido Diário", "tag": "[PORTAL OFICIAL via Querido Diário]",
                    "orgao": f"Diário oficial de {g['territory_name']}", "titulo": f"Diário oficial de {g['date'][8:10]}/{g['date'][5:7]}/{g['date'][:4]}",
                    "url": g.get("url", ""), "uf": g.get("state_code", ""), "municipio": g["territory_name"],
                    "ibge": g["territory_id"], "abrangencia": "municipio", "data": g["date"], "trechos": bons,
                    "tem_generalista": any(GENERALISTA.search(t) for t in bons),
                })
        offset += len(gs)
        time.sleep(1)
    print(f"  Querido Diário: {total or 0} edições citam médico desde {desde}; {len(out)} com trecho de seleção")
    return out


# ---------- Mais Médicos ----------
MM_PAGINAS = ["https://www.gov.br/saude/pt-br/composicao/sgtes/mais-medicos/publicacoes",
              "https://www.gov.br/saude/pt-br/composicao/sgtes/mais-medicos/chamamentos-publicos"]


def coletar_mais_medicos(anteriores):
    vistos = {m["url"]: m for m in anteriores}
    out = []
    for pagina in MM_PAGINAS:
        try:
            doc = get(pagina)
        except Exception as e:
            print(f"  Mais Médicos: {pagina} falhou ({type(e).__name__})")
            out += [m for m in anteriores if m.get("pagina") == pagina]
            continue
        for href, texto in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', doc, re.S):
            texto, href = limpo(texto), href.rstrip("/")
            if (not texto or "/mais-medicos/" not in href or href.rstrip("/") in MM_PAGINAS
                    or re.search(r"pmm-e|especialistas", f"{texto} {href}", re.I) or len(texto) < 12):
                continue
            if href in {m["url"] for m in out}:
                continue
            out.append({"titulo": texto, "url": href, "pagina": pagina,
                        "adesao_medicos": bool(re.search(r"ades[ãa]o de m[ée]dicos", texto, re.I)),
                        "visto_em": vistos.get(href, {}).get("visto_em", HOJE.isoformat()), "tag": "[PORTAL OFICIAL]"})
    print(f"  Mais Médicos: {len(out)} publicações")
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    anterior = json.loads(SAIDA.read_text(encoding="utf-8")) if SAIDA.exists() else {}
    por_uf = carregar_municipios()
    print("Coletando…")
    pci = coletar_pci(por_uf)
    qd_novos = coletar_querido()
    # diários: soma com os dos últimos 30 dias (a busca olha só os últimos dias)
    limite = (HOJE - datetime.timedelta(days=30)).isoformat()
    qd = {v["id"]: v for v in anterior.get("diarios", []) if v.get("data", "") >= limite}
    qd.update({v["id"]: v for v in qd_novos})
    mm = coletar_mais_medicos(anterior.get("mais_medicos", []))
    # primeira vez que cada concurso apareceu (para o selo "novo")
    visto = {v["id"]: v.get("visto_em") for v in anterior.get("concursos", [])}
    for v in pci:
        v["visto_em"] = visto.get(v["id"]) or HOJE.isoformat()
    saida = {
        "gerado_em": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-3))).isoformat(timespec="minutes"),
        "concursos": sorted(pci, key=lambda v: (v["inscricao_fim"] or "9999", v["uf"])),
        "diarios": sorted(qd.values(), key=lambda v: v["data"], reverse=True),
        "mais_medicos": mm,
    }
    if not pci and anterior.get("concursos"):
        saida["concursos"] = anterior["concursos"]  # PCI fora do ar: mantém a lista de ontem em vez de esvaziar a página
        saida["aviso"] = "O PCI não respondeu hoje; a lista de concursos é a da última coleta."
    DADOS.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(json.dumps(saida, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Gravado: {len(saida['concursos'])} concursos, {len(saida['diarios'])} trechos de diário, {len(mm)} publicações do Mais Médicos")


if __name__ == "__main__":
    main()
