"""Leitura só de itens e quantidades (edital sem preço, opção do usuário)."""
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from hbi.models.edital import Edital, ItemEdital
from hbi.modules.cell_extractor import escolher_coluna_qtd, extrair_quantidades, extrair_por_celulas

COLS = [40, 80, 330, 410, 490, 560]
CAB = ["I T E M", "Descrição", "Qtde contrato anterior", "Qtde utilizada", "Qtde a ser contratada"]


def _linha(c, y0, y1, textos):
    for x in COLS:
        c.line(x, y0, x, y1)
    c.line(COLS[0], y0, COLS[-1], y0); c.line(COLS[0], y1, COLS[-1], y1)
    for (a, _), t in zip(zip(COLS, COLS[1:]), textos):
        for k, parte in enumerate(t.split("\n")):
            c.drawString(a + 3, y1 - 11 - 10 * k, parte)


def _pdf(f):
    c = canvas.Canvas(str(f), pagesize=A4)
    c.setFont("Helvetica", 7)
    y = 800
    _linha(c, y - 40, y, ["I\nT\nE\nM", "Descrição", "Qtde contrato\nanterior", "Qtde\nutilizada",
                          "Qtde a ser\ncontratada"]); y -= 40
    _linha(c, y - 30, y, ["1", "Esparadrapo 100x4,5\nimpermeável", "500", "365", "500"]); y -= 30
    _linha(c, y - 20, y, ["2", "Gaze tipo queijo 91x91", "80", "80", "80"]); y -= 20
    _linha(c, y - 20, y, ["3", "Compressa de gaze estéril", "12.000", "4.000", "12.800"]); y -= 20
    _linha(c, y - 20, y, ["4", "Escova com PVPI degermante", "10", "0", "0"]); y -= 20
    c.showPage(); c.save()


def test_le_itens_e_quantidade_a_ser_contratada(tmp_path):
    f = tmp_path / "etp.pdf"
    _pdf(f)
    itens, orfas, coluna = extrair_quantidades(f)
    assert orfas == 0 and coluna == "Qtde a ser contratada"
    assert [i.item for i in itens] == [1, 2, 3, 4]
    assert [i.quantidade for i in itens] == [500, 80, 12800, 0]
    assert itens[0].descricao == "Esparadrapo 100x4,5 impermeável"
    assert all(i.valor_estimado == 0 and i.valor_total == 0 for i in itens)


def test_leitura_normal_nao_le_tabela_sem_preco(tmp_path):
    """Sem o botão, nada muda: a leitura normal continua exigindo preço."""
    f = tmp_path / "etp.pdf"
    _pdf(f)
    assert extrair_por_celulas(f)[0] == []


def test_escolha_da_coluna_de_quantidade():
    assert escolher_coluna_qtd(["Qtde contrato anterior", "Qtde utilizada", "Qtde a ser contratada"]) == 2
    assert escolher_coluna_qtd(["Quantidade"]) == 0
    assert escolher_coluna_qtd(["Qtd. a adquirir", "Consumo 2025"]) == 0
    assert escolher_coluna_qtd(["Qtd mensal", "Qtd anual"]) == 1
    assert escolher_coluna_qtd(["Saldo", "Quantidade estimada", "Qtd. registrada anterior"]) == 1
    assert escolher_coluna_qtd(["Descrição", "Unidade"]) is None


def test_gate_sem_preco_nunca_confiavel():
    itens = [ItemEdital(item=k, descricao="X", unidade="", quantidade=10 if k != 3 else 0,
                        valor_estimado=0, valor_total=0, pagina=1) for k in range(1, 6)]
    e = Edital(origem="x.pdf", itens=itens, somente_quantidades=True,
               coluna_quantidade="Qtde a ser contratada")
    d = e.diagnostico_extracao()
    assert d["gate"] == "REVISAR" and d["sem_preco"]
    assert d["itens_sem_quantidade"] == [3]
    assert "sem preço" in d["motivo_gate"]
