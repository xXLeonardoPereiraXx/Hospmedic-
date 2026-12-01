"""Whitelist de unidades de fornecimento e limpeza do campo de unidade.

A leitura por texto precisa adivinhar qual palavra é a unidade, e erra de
três jeitos: letras espaçadas pelo PDF ("UN D", "PC T", "ME TR O"), nome do
produto tomado por unidade ("Luva", "Bota") e unidade vazia. Esta lista diz
o que é unidade de verdade; o resto é tratado como suspeito.

Regras (nesta ordem, cada uma só age quando o resultado é unidade da lista):

1. letras espaçadas: tirar os espaços ("RO L" -> "ROL");
2. unidade fora da lista: procurar na descrição a quantidade do item seguida
   de uma unidade da lista ("340,0 PA") — é a coluna de unidade que a leitura
   por texto juntou à descrição.

Nenhuma regra inventa unidade: sem evidência, o campo fica como veio, e
``suspeita`` diz que precisa de conferência.
"""
from __future__ import annotations

import re

# Formas aceitas (sem ponto final, em maiúsculas, sem acento opcional).
_LISTA = r"""
UN UND UNID UNI UNIDADE UNIDADES UM U
CX CAIXA CAIXAS CXA
PCT PCTE PC PCS PACOTE PACOTES PAC
FR FRS FRC FRASCO FRASCOS FA FRA FRASCO-AMPOLA
AMP AMPOLA AMPOLAS
RL ROL ROLO ROLOS BOB BOBINA BOBINAS
L LT LTS LITRO LITROS ML G GR KG MG
M MT MTS METRO METROS M2 M3 CM
PAR PARES PA PR JOGO JOGOS JG
KIT KITS CONJ CONJUNTO CONJUNTOS CJ CONJU
GL GALAO GALOES BOMBONA BB
BOLSA BOLSAS BL BLOCO
TB TUBO TUBOS BISNAGA BISNAGAS BG
EMB EMBALAGEM EMBALAGENS ENV ENVELOPE ENVELOPES
SACHE SACHES SC SACO SACOS FD FARDO FARDOS
CR CARTELA CARTELAS BLISTER
DZ DUZIA DUZIAS CENTO MILHEIRO MIL
PECA PECAS PC PÇ
POTE POTES LATA LATAS BALDE BALDES TAMBOR
RESMA RESMAS FOLHA FOLHAS
SER SERINGA SERINGAS
CP COMPRIMIDO COMPRIMIDOS CAPSULA CAPSULAS
SV SERVICO SERVICOS
CAI CAIX
"""
_UNIDADES = set(_LISTA.split())

_SEM_ACENTO = str.maketrans("ÁÀÂÃÉÊÍÓÔÕÚÇ", "AAAAEEIOOOUC")


def _chave(u: str) -> str:
    return u.upper().translate(_SEM_ACENTO).strip().rstrip(".").replace(" ", "")


def eh_unidade(u: str) -> bool:
    """Unidade da lista? Aceita a primeira palavra ("PCT 100 UN.", "GALÃO 5L")."""
    if not u or not u.strip():
        return False
    primeira = u.strip().split()[0]
    return _chave(primeira) in _UNIDADES or _chave(u) in _UNIDADES


def juntar_letras(u: str) -> str:
    """'UN D' -> 'UND', 'ME TR O' -> 'METRO' — só quando vira unidade da lista."""
    if not u or " " not in u.strip():
        return u
    partes = u.strip().split()
    if not all(re.fullmatch(r"[A-Za-zÀ-ú.]+", p) for p in partes):
        return u          # "PCT 100 UN." é unidade com conteúdo, não letras espaçadas
    junto = "".join(partes)
    if _chave(junto) in _UNIDADES:
        return junto
    return u


def _num(t: str) -> float | None:
    t = t.strip()
    try:
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", t):
            return float(t.replace(".", ""))
        return float(t.replace(".", "").replace(",", "."))
    except ValueError:
        return None


_QTD_UND = re.compile(r"(?<![\d.,])(\d[\d.,]*)\s+([A-Za-zÀ-ú]{1,10})\.?(?![A-Za-zÀ-ú])")


# Medidas: depois de um número na descrição são capacidade/tamanho ("CAP 160
# ML", "500 G"), não a unidade de fornecimento — nunca vêm da descrição.
_MEDIDAS = {"L", "LT", "LTS", "LITRO", "LITROS", "ML", "G", "GR", "KG", "MG",
            "M", "MT", "MTS", "METRO", "METROS", "M2", "M3", "CM", "U", "UM", "MIL"}


def eh_medida(u: str) -> bool:
    """ML, L, G, KG, M, CM...: pode ser medida da descrição, não da coluna."""
    return _chave(u) in _MEDIDAS


def da_descricao(descricao: str, quantidade: float) -> str:
    """Unidade que a leitura por texto deixou na descrição: '340,0 PA' com qtd 340."""
    for m in _QTD_UND.finditer(descricao or ""):
        q = _num(m.group(1))
        chave = _chave(m.group(2))
        if (q is not None and abs(q - quantidade) < 0.01 and chave in _UNIDADES
                and chave not in _MEDIDAS):
            return m.group(2)
    return ""


# Unidade escrita com rótulo dentro da célula da descrição, quando o edital
# não tem coluna de unidade (UEL: "Cód.GMS: 6510.25300 Cód. CATMAT: 0368161
# Unid. Padrão: PECA BOLSA DE TRANSFERÊNCIA..."). Rótulo explícito vale mais
# que a heurística quantidade+palavra, e aceita até medida (Unid. Padrão: LITRO).
_ROTULO = re.compile(
    r"\bUnid(?:ade)?\.?\s*(?:Padr[ãa]o|de\s+(?:Medida|Fornecimento|Compra))\s*:\s*"
    r"([A-Za-zÀ-ú][A-Za-zÀ-ú\-]*)", re.I)


def de_rotulo(descricao: str) -> str:
    """'... Unid. Padrão: PECA ...' -> 'PECA' (só se for unidade da lista)."""
    m = _ROTULO.search(descricao or "")
    if m and eh_unidade(m.group(1)):
        return m.group(1).upper()
    return ""


def corrigir(itens) -> int:
    """Aplica as regras da whitelist aos itens; devolve quantos mudaram."""
    mudou = 0
    for it in itens:
        antes = it.unidade or ""
        u = juntar_letras(antes)
        if not eh_unidade(u):
            achada = de_rotulo(it.descricao) or da_descricao(it.descricao, it.quantidade)
            if achada:
                u = achada
        if u != antes:
            it.unidade = u
            mudou += 1
    return mudou


def suspeitas(itens) -> list[int]:
    """Itens cuja unidade está vazia ou fora da lista (para conferência)."""
    return [it.item for it in itens if not eh_unidade(it.unidade or "")]


def completar_de_outra_tabela(itens, caminho) -> int:
    """Preenche unidades vazias com outra tabela do mesmo edital.

    Quitandinha PE 44/2026: a tabela das págs. 2–22 tem unidade e quantidade
    (sem preço); a das págs. 23–32 tem quantidade e preço (sem unidade). A
    leitura fica com a de preço e a unidade vinha vazia em todos os itens.

    Casa pelo número do item E pela quantidade, e exige que a descrição
    comece igual (3 primeiras palavras): o documento pode ter várias
    tabelas com a mesma numeração. Só preenche com candidato único.
    Devolve quantos itens foram preenchidos.
    """
    faltam = [it for it in itens if not eh_unidade(it.unidade or "")]
    if not itens or len(faltam) < max(3, len(itens) * 0.5):
        return 0
    from hbi.modules.cell_extractor import extrair_quantidades

    try:
        outra, _, _ = extrair_quantidades(caminho)
    except Exception:  # noqa: BLE001 — leitura extra, nunca derruba a análise
        return 0

    def inicio(d):
        return tuple(re.findall(r"[A-Z0-9]+", (d or "").upper().translate(_SEM_ACENTO))[:3])

    cand: dict = {}
    for o in outra:
        u = juntar_letras(o.unidade or "")
        if eh_unidade(u) and o.quantidade:
            cand.setdefault((o.item, round(o.quantidade, 3)), []).append((inicio(o.descricao), u))
    n = 0
    for it in faltam:
        opcoes = {u for ini, u in cand.get((it.item, round(it.quantidade, 3)), [])
                  if ini == inicio(it.descricao)}
        if len(opcoes) == 1:
            it.unidade = opcoes.pop()
            n += 1
    # Cota reservada (ME/EPP) é o mesmo produto do item principal, com outro
    # número ("249 — cota divisível do lote 15"). Sem par na outra tabela,
    # herda a unidade do item com a descrição INTEIRA igual (só o começo não
    # basta: em edital lido por OCR, trechos genéricos como "externamente os
    # dados de identificação, procedência..." se repetem — São José dos
    # Pinhais PE 212/2026).
    def chave(d):
        return tuple(re.findall(r"[A-Z0-9]+", (d or "").upper().translate(_SEM_ACENTO)))

    por_desc: dict = {}
    for it in itens:
        if eh_unidade(it.unidade or ""):
            por_desc.setdefault(chave(it.descricao), set()).add(it.unidade)
    for it in itens:
        if not eh_unidade(it.unidade or "") and len(chave(it.descricao)) >= 3:
            opcoes = por_desc.get(chave(it.descricao), set())
            if len(opcoes) == 1:
                it.unidade = next(iter(opcoes))
                n += 1
    return n
