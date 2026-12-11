"""Filtros de texto do radar.

O que é "médico como cargo", o que é ato de seleção, o que é licitação de empresa, o que é relatório/plano de governo.
"""
import re
import unicodedata

# "médico" como cargo/função/serviço contratado (não atestado, exame, material etc.)
CARGO = re.compile(
    r"m[ée]dic[oa]s?\s*(?:[-–(]\s*)?(?:cl[íi]nic[oa]|generalista|plantonista|socorrista|emergencista|do\s+psf|da\s+esf|de\s+sa[úu]de\s+da\s+fam|"
    r"da\s+fam[íi]lia|da\s+estrat[ée]gia|de\s+ubs|da\s+aten[çc][ãa]o\s+b[áa]sica|\d{2}\s*h|\(\s*\d{2}\s*h)|"
    r"(?:cargo|fun[çc][ãa]o|emprego|contrata[çc][ãa]o|credenciamento|sele[çc][ãa]o|admiss[ãa]o|nomea[çc][ãa]o|convoca[çc][ãa]o)\s+"
    r"(?:de|para|do|da|dos)\s+(?:\w+\s+){0,3}?m[ée]dic|servi[çc]os\s+m[ée]dicos|plant[õo]es\s+m[ée]dicos|profissionais?\s+m[ée]dic|"
    r"\bm[ée]dico\s*[-–]\s*(?:psf|esf|ubs|upa)|"
    r"\bm[ée]dic[oa]\s+(?:[a-zà-ü]+(?:ista|logo|loga|iatra|atra|ologista))\b", re.I)
ATO = re.compile(r"seletiv|contrata|credenci|chamamento|edital|concurso|convoca|admiss|nomea|vaga|plant[ãa]o|inscri|homolog|classifica", re.I)
RUIDO = re.compile(r"veterin|medicamento|m[ée]dico[- ]hospitalar|atestado\s+m[ée]dico|per[íi]cia\s+m[ée]dica|exame\s+m[ée]dico|laudo\s+m[ée]dico", re.I)
LICITACAO = re.compile(r"preg[ãa]o|licita[çc]|tomada de pre[çc]|registro de pre[çc]|empresa especializada|pessoa jur[íi]dica especializada", re.I)
RELATORIO = re.compile(r"\beixos? (estrat[ée]gico|i\b)|diagn[óo]stico situacional|plano (municipal|plurianual|de sa[úu]de)|"
                       r"\bPPA\b|\bLDO\b|\bLOA\b|relat[óo]rio (anual|de gest[ãa]o|quadrimestral)|atendimentos realizados|"
                       r"presta[çc][ãa]o de contas|audi[êe]ncia p[úu]blica", re.I)
# sinais de seleção de pessoa (concurso, processo seletivo, credenciamento de profissional): ficam mesmo com "licitação" perto
PESSOA = re.compile(r"processo seletivo|concurso p[úu]blico|credenciamento de (profissionais|m[ée]dicos)|chamamento p[úu]blico|"
                    r"convoca|nomea|admiss|classifica[çc][ãa]o", re.I)
# fase que já passou da inscrição
ENCERRADO = re.compile(r"\bencerrad[oa]s?\b|\bhomologad[oa]\b|resultado (final|definitivo|de prova)|\bcancelad[oa]\b|"
                       r"\brevogad[oa]\b|gabarito|classifica[çc][ãa]o final", re.I)

# funções que um recém-formado com CRM costuma poder ocupar (quem decide é o requisito do edital)
GENERALISTA = re.compile(r"cl[íi]nic[oa] geral|generalista|plantonista|socorrista|emergencista|\bpsf\b|\besf\b|sa[úu]de da fam[íi]lia|"
                         r"estrat[ée]gia (de )?sa[úu]de|aten[çc][ãa]o (b[áa]sica|prim[áa]ria)|\bubs\b|\bupa\b|pronto[- ]?(socorro|atendimento)|"
                         r"m[ée]dic[oa] (i|ii|iii|20 ?h|40 ?h|\d{2} ?horas)\b|m[ée]dic[oa] (diarista|rotineiro|regulador)|"
                         r"^m[ée]dic[oa]s?$|^m[ée]dic[oa] ?[-–(]? ?\d{2} ?h", re.I)
NAO_E_VAGA_DE_MEDICO = re.compile(r"veterin|professor|docente|residen|preceptor|biom[ée]dic|tutor", re.I)
# especialidade escrita no cargo, mesmo quando vem junto de "plantonista" ("Médico - Cardiologia Plantonista")
ESPECIALIDADE = re.compile(r"[a-zà-ü]+(ologia|ologista|iatra|iatria|logo|loga|cirurgi|anestesi|ortoped|obstetr|pediatr|ginecolog|"
                           r"radiolog|intensivista|neonatolog|infectolog|nefrolog|urolog|oftalmolog|otorrino|dermatolog)|"
                           r"\bperito\b|auditor|do trabalho|acupuntur|homeopat|medicina (do trabalho|esportiva|legal)", re.I)


def sem_acento(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().strip()


def tipo_cargo(cargo):
    """'generalista' | 'especialidade' | None (não é vaga de médico). [INFERÊNCIA] pelo nome do cargo."""
    if NAO_E_VAGA_DE_MEDICO.search(cargo):
        return None
    if ESPECIALIDADE.search(cargo):
        return "especialidade"
    if GENERALISTA.search(cargo.strip()):
        return "generalista"
    return "especialidade"


def trechos(texto, maximo=20):
    """Janelas de texto em que 'médico' aparece como cargo/serviço e há um ato de seleção perto."""
    linhas = [l.strip() for l in texto.split("\n")]
    out, ultimo = [], -99
    for i, l in enumerate(linhas):
        if not CARGO.search(l) and not (i + 1 < len(linhas) and CARGO.search(l + " " + linhas[i + 1])):
            continue
        if i - ultimo <= 6:
            continue
        ultimo = i
        janela = re.sub(r"\s+", " ", " ".join(linhas[max(0, i - 4): i + 5])).strip()
        perto = " ".join(linhas[max(0, i - 2): i + 3])
        if not ATO.search(perto) or (RUIDO.search(l) and not CARGO.search(l)):
            continue
        if RELATORIO.search(janela) and not PESSOA.search(janela):
            continue
        if LICITACAO.search(janela) and not PESSOA.search(janela):
            continue
        m = CARGO.search(janela)
        ini = max(0, (m.start() if m else 0) - 250)
        out.append(("…" if ini else "") + janela[ini: ini + 600])
    return list(dict.fromkeys(out))[:maximo]


# Para os diários do país inteiro: o trecho tem de falar de seleção ABERTA de pessoa, não de contrato com empresa,
# posse/nomeação de quem já passou, processo disciplinar etc.
ABERTURA = re.compile(r"processo seletivo|concurso p[úu]blico|chamamento p[úu]blico|credenciamento|inscri[çc][õo]es|"
                      r"edital de abertura|contrata[çc][ãa]o tempor[áa]ria|sele[çc][ãa]o simplificada|abertura de vagas|"
                      r"cadastro reserva|vagas? para m[ée]dic", re.I)
NAO_ABERTURA = re.compile(r"\bltda\b|\beireli\b|\bs/?s\b|\bcnpj\b|empresa|contratad[ao]\s*:|credenciad[ao]\s*:|extrato|"
                          r"homologa|\bposse\b|nomeia|nomea[çc][ãa]o|exonera|sindic[âa]ncia|processo administrativo|"
                          r"disciplinar|penalidade|aditivo|ratifica|resultado|classifica[çc][ãa]o final|gratifica|"
                          r"f[ée]rias|licen[çc]a|aposentadoria|progress[ãa]o|menor pre[çc]o|jur[íi]dic|inexigibilidade|nomear|rescis|"
                          r"aprovad[oa]s?|comparecer|considerando|tcu\b|retifica|classif\.|lista de classifica", re.I)


def trecho_de_vaga_aberta(t):
    return bool(ABERTURA.search(t)) and not NAO_ABERTURA.search(t)
