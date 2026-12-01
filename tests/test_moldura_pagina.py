"""Moldura da página não pode ser tomada como a tabela (Ponta Grossa 171/2026)."""
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from hbi.modules.cell_extractor import extrair_por_celulas, sequencia_ok

COLS = [56, 83, 107, 246, 285, 326, 389, 427, 474, 538]


def _linha(c, y0, y1, textos):
    for x in COLS:
        c.line(x, y0, x, y1)
    c.line(COLS[0], y0, COLS[-1], y0); c.line(COLS[0], y1, COLS[-1], y1)
    for (a, _), t in zip(zip(COLS, COLS[1:]), textos):
        c.drawString(a + 2, y1 - 11, t)


def test_pagina_com_uma_linha_e_moldura(tmp_path):
    f = tmp_path / "tr.pdf"
    c = canvas.Canvas(str(f), pagesize=A4)
    c.setFont("Helvetica", 6)
    _linha(c, 780, 800, ["Lote", "Item", "Descrição", "Cód.", "Cód.", "Unidade", "Qtde", "Valor Unit.", "Total"])
    _linha(c, 750, 780, ["1", "1", "Agulha 13x4,5", "445263", "141783", "CAIXA", "100", "R$ 10,60", "R$ 1.060,00"])
    _linha(c, 720, 750, ["2", "2", "Agulha 20x5,5", "445264", "141784", "CAIXA", "10", "R$ 11,03", "R$ 110,30"])
    c.showPage(); c.setFont("Helvetica", 6)
    c.rect(0, 0, A4[0], A4[1])                     # moldura da página inteira
    _linha(c, 600, 780, ["3", "3", "Cateter 20g", "437184", "137810", "UNIDADE", "20", "R$ 5,19", "R$ 103,80"])
    c.showPage(); c.save()
    itens, orfas = extrair_por_celulas(f)
    assert [i.item for i in itens] == [1, 2, 3] and sequencia_ok(itens) and orfas == 0
    assert itens[2].descricao == "Cateter 20g" and itens[2].valor_total == 103.80
