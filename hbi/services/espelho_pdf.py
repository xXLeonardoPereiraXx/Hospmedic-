"""Espelho de critérios em PDF, pronto para imprimir ou arquivar.

Gera, a partir do :class:`Edital` já analisado, um documento com:

* identificação do certame e informações gerais (sessão, portal, validade da
  proposta, participação local/regional, contatos);
* pontos a conferir (divergências entre o texto e o nome do arquivo);
* o veredito e a justificativa;
* os critérios do Espelho de Documentos, por categoria, com a situação e a
  evidência textual de cada um.

Usa só as fontes embutidas do PDF (Helvetica), que cobrem a acentuação do
português e funcionam em qualquer servidor — sem depender de fontes
instaladas. Por isso não há símbolos como ✓ ou ⚠, que essas fontes não têm.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from hbi import __version__
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

from hbi.models.edital import Edital
from hbi.utils.text import float_para_brl

# identidade HospMedic
AZUL = colors.HexColor("#203763")
VERDE = colors.HexColor("#649A06")
CINZA = colors.HexColor("#5b6576")
FUNDO = colors.HexColor("#eef1f6")
COR_IMPACTO = {
    "no_go": colors.HexColor("#b42318"),
    "atencao": colors.HexColor("#b54708"),
    "go": colors.HexColor("#3f6b04"),
    "checklist": CINZA,
}
ROTULO_IMPACTO = {
    "no_go": "Impeditivo", "atencao": "Exige conferência",
    "go": "Favorável", "checklist": "Documento",
}
COR_VEREDITO = {"go": COR_IMPACTO["go"], "no_go": COR_IMPACTO["no_go"],
                "revisar": COR_IMPACTO["atencao"], "ilegivel": COR_IMPACTO["no_go"]}

_base = getSampleStyleSheet()
TITULO = ParagraphStyle("t", parent=_base["Title"], fontName="Helvetica-Bold",
                        fontSize=17, textColor=AZUL, alignment=TA_LEFT, spaceAfter=2)
SUB = ParagraphStyle("s", parent=_base["Normal"], fontSize=9.5, textColor=CINZA)
H2 = ParagraphStyle("h2", parent=_base["Heading2"], fontName="Helvetica-Bold",
                    fontSize=11.5, textColor=AZUL, spaceBefore=10, spaceAfter=4)
TXT = ParagraphStyle("x", parent=_base["Normal"], fontSize=9, leading=11.5)
PEQ = ParagraphStyle("p", parent=TXT, fontSize=7.8, leading=9.6, textColor=CINZA)
ROT = ParagraphStyle("r", parent=TXT, fontName="Helvetica-Bold", textColor=AZUL)


def _p(texto, estilo=TXT) -> Paragraph:
    return Paragraph(escape(str(texto or "")), estilo)


def _tabela_info(edital: Edital) -> Table:
    i = edital.info or {}
    s, v, lr = i.get("sessao") or {}, i.get("validade") or {}, i.get("local_regional") or {}
    c, po, o = i.get("contatos") or {}, i.get("portal") or {}, i.get("origem") or {}

    sessao = s.get("data_sessao", "não identificada")
    if s.get("hora_sessao"):
        sessao += " às " + s["hora_sessao"]
    if lr.get("local_regional"):
        local = f"Sim: {lr.get('tipo', '')}"
    else:
        local = "Não identificado no edital"
    if getattr(edital, "somente_quantidades", False):
        valor = f"sem preço por item no edital ({len(edital.itens)} itens, só quantidades)"
    elif edital.itens:
        valor = f"R$ {float_para_brl(edital.soma_itens)} (soma dos {len(edital.itens)} itens)"
    elif edital.valor_total_estimado is not None:
        valor = f"R$ {float_para_brl(edital.valor_total_estimado)} (referência informada no edital)"
    else:
        valor = "não identificado"

    linhas = [
        ("Órgão", f"{o.get('orgao') or edital.orgao or 'não identificado'}"
                  f"{' - ' + o['uf'] if o.get('uf') else ''}"),
        ("Pregão", edital.numero_pregao or "não identificado"),
        ("Sessão pública", sessao),
        ("Portal de disputa", po.get("portal", "não identificado")),
        ("Validade da proposta",
         f"{v['validade_proposta_dias']} dias" if v.get("validade_proposta_dias") else "não identificada"),
        ("Participação local/regional", local),
        ("Valor", valor),
        ("E-mails do órgão", ", ".join(c.get("emails") or []) or "não identificados"),
        ("Telefones", ", ".join(c.get("telefones") or []) or "não identificados"),
    ]
    if c.get("pregoeiro"):
        linhas.append(("Pregoeiro(a)", c["pregoeiro"]))
    dados = [[_p(a, ROT), _p(b)] for a, b in linhas]
    t = Table(dados, colWidths=[45 * mm, 125 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), FUNDO),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#d4dae4")),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def _tabela_condicoes(condicoes: dict) -> Table:
    """Condições comerciais: valor encontrado e o trecho do edital que o traz."""
    rotulos = [
        ("validade_produtos", "Validade mínima dos produtos"),
        ("prazo_pagamento", "Prazo de pagamento"),
        ("prazo_entrega", "Prazo de entrega"),
        ("vigencia_arp", "Vigência da ata (ARP)"),
    ]
    dados = [[_p("Condição", ROT), _p("Valor no edital", ROT), _p("Evidência", ROT)]]
    for chave, rotulo in rotulos:
        c = condicoes.get(chave) or {}
        if c.get("valor"):
            dados.append([_p(rotulo), _p(c["valor"]), _p(c.get("evidencia", "")[:260], PEQ)])
        else:
            dados.append([_p(rotulo), _p("não identificado no edital", PEQ), _p("")])
    t = Table(dados, colWidths=[52 * mm, 50 * mm, 68 * mm], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), FUNDO),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#d4dae4")),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]))
    return t


def _logo() -> Image | None:
    """Logo HospMedic para o topo do espelho; sem ela, o PDF sai igual."""
    caminho = Path(__file__).resolve().parents[2] / "webapp" / "static" / "hospmedic-logo.png"
    if not caminho.exists():
        return None
    largura = 38 * mm
    return Image(str(caminho), width=largura, height=largura * 275 / 403, hAlign="LEFT")


def _tabela_criterios(criterios) -> Table:
    dados = [[_p("Critério", ROT), _p("Situação", ROT), _p("Evidência no edital", ROT)]]
    estilos = [
        ("BACKGROUND", (0, 0), (-1, 0), FUNDO),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#d4dae4")),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]
    for k, c in enumerate(criterios, start=1):
        cor = COR_IMPACTO.get(c.impacto, CINZA) if c.presente else CINZA
        sit = ("Encontrado" if c.presente else "Não encontrado")
        if c.presente and c.impacto in ("no_go", "atencao"):
            sit += f" - {ROTULO_IMPACTO[c.impacto]}"
        estilo_sit = ParagraphStyle("sit", parent=TXT, textColor=cor,
                                    fontName="Helvetica-Bold" if c.presente else "Helvetica")
        dados.append([_p(c.nome), _p(sit, estilo_sit),
                      _p(c.evidencia[:260] if c.presente else "", PEQ)])
    t = Table(dados, colWidths=[58 * mm, 34 * mm, 78 * mm], repeatRows=1)
    t.setStyle(TableStyle(estilos))
    return t


def _rodape(canvas, doc):
    canvas.saveState()
    if getattr(doc, "_hbi_ocr", False):
        canvas.setFont("Helvetica-Bold", 8)
        canvas.setFillColor(VERMELHO)
        canvas.drawCentredString(105 * mm, 5.5 * mm,
                                 "EDITAL LIDO POR OCR - conferir item a item no PDF original")
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(CINZA)
    canvas.drawString(15 * mm, 10 * mm,
                      f"HBI v{__version__} - HospMedic Bid Intelligence | Análise automática: "
                      "a decisão de participar exige revisão humana.")
    canvas.drawRightString(195 * mm, 10 * mm,
                           f"Gerado em {datetime.now():%d/%m/%Y %H:%M} | página {doc.page}")
    canvas.setStrokeColor(VERDE)
    canvas.setLineWidth(1.2)
    canvas.line(15 * mm, 14 * mm, 195 * mm, 14 * mm)
    canvas.restoreState()


VERMELHO = colors.HexColor("#b42318")


def _faixa_ocr(edital: Edital) -> list:
    """Faixa vermelha no topo quando houve OCR (ou páginas que não foram lidas)."""
    from hbi.models.edital import _faixas_de_paginas
    from hbi.modules.ocr import AVISO_LONGO

    blocos = []
    if getattr(edital, "somente_quantidades", False):
        blocos.append((
            "LEITURA SÓ DE ITENS E QUANTIDADES (opção marcada pelo usuário)",
            f"O edital não traz preço por item. Foram lidos item, descrição e a quantidade da "
            f"coluna \"{edital.coluna_quantidade or 'não identificada'}\". Sem preço não há "
            "conferência automática pela conta quantidade × valor: confira no PDF a coluna de "
            "quantidade e as descrições. Os valores ficam em branco na planilha."))
    if getattr(edital, "paginas_ocr", None) and edital.lido_por_ocr:
        blocos.append((f"ATENÇÃO: EDITAL LIDO POR OCR (páginas "
                       f"{_faixas_de_paginas(edital.paginas_ocr)})", AVISO_LONGO))
    if getattr(edital, "paginas_sem_ocr", None):
        blocos.append((f"PÁGINAS NÃO LIDAS ({_faixas_de_paginas(edital.paginas_sem_ocr)})",
                       "Estão como imagem ou com fonte ilegível e o OCR não está disponível "
                       "neste computador. Itens e exigências dessas páginas podem estar "
                       "faltando nesta análise."))
    out = []
    branco = ParagraphStyle("ob", parent=TXT, textColor=colors.white, fontSize=9.2, leading=12)
    titulo = ParagraphStyle("ot", parent=branco, fontName="Helvetica-Bold", fontSize=11.5,
                            leading=14)
    for tit, corpo in blocos:
        t = Table([[_p(tit, titulo)], [_p(corpo, branco)]], colWidths=[180 * mm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), VERMELHO),
            ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, 0), 7), ("BOTTOMPADDING", (0, -1), (-1, -1), 8),
        ]))
        out += [t, Spacer(1, 8)]
    return out


def gerar_pdf_espelho(edital: Edital, destino: str | Path,
                      nome_exibido: str | None = None) -> Path:
    """Gera o espelho de critérios em PDF e devolve o caminho do arquivo."""
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(destino), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
        topMargin=14 * mm, bottomMargin=18 * mm,
        title=f"Espelho de critérios - {edital.numero_pregao or ''}",
        author="HBI - HospMedic",
    )
    h: list = []
    logo = _logo()
    if logo is not None:
        h.append(logo)
        h.append(Spacer(1, 4))
    h += [
        _p("Espelho de Critérios", TITULO),
        _p(nome_exibido or Path(edital.origem).name, SUB),
        Spacer(1, 8),
    ]
    h += _faixa_ocr(edital)
    h += [
        _p("Informações gerais", H2),
        _tabela_info(edital),
        _p("Condições comerciais", H2),
        _tabela_condicoes((edital.info or {}).get("condicoes") or {}),
    ]

    divergencias = (edital.info or {}).get("divergencias") or []
    if divergencias:
        h.append(_p("Pontos a conferir", H2))
        for d in divergencias:
            h.append(_p(f"Atenção: {d}", ParagraphStyle(
                "d", parent=TXT, textColor=COR_IMPACTO["atencao"])))

    v = edital.validacao
    if v is not None:
        cor = COR_VEREDITO.get(v.veredito, CINZA)
        h.append(_p("Veredito", H2))
        h.append(KeepTogether([
            _p(v.veredito.upper().replace("_", "-"), ParagraphStyle(
                "v", parent=TXT, fontName="Helvetica-Bold", fontSize=13, textColor=cor,
                leading=16)),
            _p(v.justificativa),
        ]))
        ordem: list[str] = []
        por_cat: dict[str, list] = {}
        for c in v.criterios:
            cat = c.categoria or "Outros"
            if cat not in por_cat:
                ordem.append(cat)
                por_cat[cat] = []
            por_cat[cat].append(c)
        for cat in ordem:
            cs = por_cat[cat]
            achados = sum(1 for c in cs if c.presente)
            h.append(_p(f"{cat} ({achados} de {len(cs)} encontrados)", H2))
            h.append(_tabela_criterios(cs))

    doc._hbi_ocr = edital.lido_por_ocr
    doc.build(h, onFirstPage=_rodape, onLaterPages=_rodape)
    return destino
