"""1.1.4 — unidade no rótulo da descrição (UEL), unidade de outra tabela do
edital e cotas reservadas (Quitandinha), réguas de cabeçalho/rodapé e
cabeçalho com "página X de Y" na leitura pelas bordas."""
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from hbi.models.edital import ItemEdital
from hbi.modules import cell_extractor, unidades
from hbi.modules.cell_extractor import extrair_por_celulas, sequencia_ok

COLS = [64, 115, 165, 371, 414, 478, 553]


def _item(n, desc, und="", qtd=10.0):
    return ItemEdital(item=n, descricao=desc, unidade=und, quantidade=qtd,
                      valor_estimado=1.0, valor_total=qtd, pagina=1)


# --- rótulo "Unid. Padrão:" ------------------------------------------------

def test_unidade_do_rotulo_na_descricao_e_descricao_fica_completa():
    desc = ("Cód.GMS: 6510.25300 Cód. CATMAT: 0368161 Unid. Padrão: PECA BOLSA DE "
            "TRANSFERÊNCIA PARA HEMOCOMPONENTE COM CAPACIDADE PARA 300ML")
    it = _item(1, desc)
    unidades.corrigir([it])
    assert it.unidade == "PECA"
    assert it.descricao == desc            # códigos ficam: descritivo completo


def test_rotulo_substitui_palavra_solta_da_descricao():
    # UEL na 1.1.3: "CST" (de "1000 CST") e "SONDA" viravam unidade
    it = _item(16, "Cód. CATMAT: 397391 Unid. Padrão: UNIDADE ÓLEO DE SILICONE 1000 CST", "CST")
    unidades.corrigir([it])
    assert it.unidade == "UNIDADE"


def test_rotulo_desconhecido_nao_vira_unidade():
    assert unidades.de_rotulo("Unid. Padrão: XPTO abc") == ""
    assert unidades.de_rotulo("Unidade de medida: CAIXA com 100") == "CAIXA"


# --- unidade de outra tabela do edital ----------------------------------------

def _outra_tabela(monkeypatch, linhas):
    monkeypatch.setattr(cell_extractor, "extrair_quantidades",
                        lambda caminho: (linhas, 0, "QUANT"))


def test_unidade_vem_da_tabela_sem_preco_com_mesmo_item_e_quantidade(monkeypatch):
    itens = [_item(1, "ABAIXADOR DE LINGUA PACOTE COM 100", qtd=500),
             _item(2, "ACIDOS GRAXOS ESSENCIAIS 100ML", qtd=600),
             _item(3, "AGUA OXIGENADA 10 VOLUMES", qtd=30)]
    _outra_tabela(monkeypatch, [
        _item(1, "ABAIXADOR DE LINGUA PACOTE COM 100", "PACOTE", 500),
        _item(2, "ACIDOS GRAXOS ESSENCIAIS 100ML", "UNIDADE", 600),
        _item(3, "AGUA OXIGENADA 10 VOLUMES", "FRASCO", 31),    # quantidade não bate
        _item(1, "OUTRA TABELA QUALQUER", "CAIXA", 500)])        # descrição não bate
    assert unidades.completar_de_outra_tabela(itens, "x.pdf") == 2
    assert [i.unidade for i in itens] == ["PACOTE", "UNIDADE", ""]


def test_cota_reservada_herda_a_unidade_do_item_principal(monkeypatch):
    principal = [_item(n, f"PRODUTO {n} DESCARTAVEL ESTERIL", qtd=100) for n in range(1, 5)]
    cota = _item(5, "PRODUTO 2 DESCARTAVEL ESTERIL", qtd=25)
    _outra_tabela(monkeypatch, [_item(n, f"PRODUTO {n} DESCARTAVEL ESTERIL", "CAIXA", 100)
                                for n in range(1, 5)])
    itens = principal + [cota]
    unidades.completar_de_outra_tabela(itens, "x.pdf")
    assert cota.unidade == "CAIXA"


def test_com_unidades_preenchidas_nao_le_outra_tabela(monkeypatch):
    def nao_chamar(caminho):
        raise AssertionError("não devia ler outra tabela")
    monkeypatch.setattr(cell_extractor, "extrair_quantidades", nao_chamar)
    itens = [_item(n, f"PRODUTO {n}", "UN") for n in range(1, 6)]
    assert unidades.completar_de_outra_tabela(itens, "x.pdf") == 0


# --- leitura pelas bordas -----------------------------------------------------

def _linha(c, y0, y1, textos):
    for x in COLS:
        c.line(x, y0, x, y1)
    c.line(COLS[0], y0, COLS[-1], y0); c.line(COLS[0], y1, COLS[-1], y1)
    for (a, _), t in zip(zip(COLS, COLS[1:]), textos):
        c.drawString(a + 2, y1 - 11, t)


def _reguas(c, pagina):
    # réguas de cabeçalho e rodapé quase da largura da tabela, e o cabeçalho
    # com número da página
    c.line(62, A4[1] - 104, 556, A4[1] - 104)
    c.line(62, A4[1] - 764, 556, A4[1] - 764)


def test_pagina_com_uma_linha_entre_reguas_de_cabecalho_e_rodape(tmp_path):
    f = tmp_path / "tr.pdf"
    c = canvas.Canvas(str(f), pagesize=A4)
    c.setFont("Helvetica", 6)
    _reguas(c, 1)
    _linha(c, 700, 720, ["ITEM", "CÓDIGO", "DESCRIÇÃO", "QUANT", "VALOR UNIT", "VALOR TOTAL"])
    y = 700
    for n in range(1, 4):
        _linha(c, y - 30, y, [str(n), "16358", f"Produto {n}", "10", "R$ 2,00", "R$ 20,00"])
        y -= 30
    c.showPage(); c.setFont("Helvetica", 6)
    _reguas(c, 2)                                   # Quitandinha pág. 33
    _linha(c, 620, 680, ["4", "24771", "Leitor de glicose", "75", "R$ 709,99", "R$ 53.249,25"])
    c.showPage(); c.save()
    itens, orfas = extrair_por_celulas(f)
    assert [i.item for i in itens] == [1, 2, 3, 4] and sequencia_ok(itens) and orfas == 0
    assert itens[3].valor_total == 53249.25


def test_cabecalho_com_pagina_x_de_y_dentro_da_tabela_nao_e_orfa(tmp_path):
    f = tmp_path / "uel.pdf"
    c = canvas.Canvas(str(f), pagesize=A4)
    n = 0
    for pag in range(1, 5):
        c.setFont("Helvetica", 6)
        _linha(c, 760, 780, ["Protocolo", "n° 25.816.656-6",
                             f"Pregão Eletrônico nº 035/2026 EDITAL (página {pag} de 64)", "", "", ""])
        _linha(c, 740, 760, ["ITEM", "CÓDIGO", "DESCRIÇÃO", "QUANT", "VALOR UNIT", "VALOR TOTAL"])
        y = 740
        for _ in range(2):
            n += 1
            _linha(c, y - 30, y, [str(n), "25193", f"Produto {n}", "100", "24,55", "2.455,00"])
            y -= 30
        c.showPage()
    c.save()
    itens, orfas = extrair_por_celulas(f)
    assert [i.item for i in itens] == list(range(1, 9)) and orfas == 0


# --- critérios ME/EPP (UEL, SESA, Palmeira) ----------------------------------
from hbi.modules import edital_validator


def _crit(texto, nome):
    c = next(c for c in edital_validator.validar(texto).criterios if c.nome.startswith(nome))
    return c.presente, c.evidencia or ""


def test_itens_nao_exclusivos_nao_e_exclusiva():
    t = "5.20 Em relação a itens não exclusivos para participação de microempresas, empresas de pequeno porte."
    assert not _crit(t, "Exclusiva ME/EPP")[0]


def test_lote_exclusivo_para_participacao_com_quebra_de_linha():
    t = ("5.20 Em relação a itens não exclusivos para participação de microempresas. "
         "7.1 a) Itens n. 05, 12, 13, 14 e 15 - LOTE EXCLUSIVO para participação de "
         "empresas enquadradas como\nME-EPPMEI; b) Itens n. 01, 02 - AMPLA")
    ok, ev = _crit(t, "Exclusiva ME/EPP")
    assert ok and "LOTE EXCLUSIVO" in ev


def test_formas_de_exclusividade_sesa_e_palmeira():
    assert _crit("ficam reservados exclusivamente para a contratação de microempresas e "
                 "empresas de pequeno porte o lote: 2, 4, 6.", "Exclusiva ME/EPP")[0]
    assert _crit("cujo valor unitário não ultrapasse R$ 80.000,00 (oitenta mil reais), a "
                 "participação será exclusiva de Microempresas (ME) e Empresas de Pequeno Porte",
                 "Exclusiva ME/EPP")[0]


def test_cota_reservada_com_sigla_distante():
    t = ("d) Item n. 07, 09, 12 - COTA RESERVADA para participação exclusiva de empresas "
         "enquadradas como ME-EPP-MEI.")
    assert _crit(t, "Cota reservada")[0]


# --- mapeamento e faixas repetidas (Prudentópolis, Guarapuava) ----------------
from hbi.modules.cell_extractor import _mapa_colunas


def test_qtd_total_e_quantidade_nao_valor_total():
    m = _mapa_colunas(["Item", "Descrição", "Unid.", "Qtd. Total", "Valor Unit.", "Valor Total"],
                      [30, 200, 30, 40, 50, 50])
    assert m["qtd"] == 3 and m["total"] == 5 and m["unit"] == 4


def test_fim_de_descricao_igual_em_varias_paginas_nao_e_descartado(tmp_path):
    # Guarapuava: vários itens terminam com a mesma frase, que passa para a
    # página seguinte; repetida em 3+ páginas, era tratada como cabeçalho
    f = tmp_path / "g.pdf"
    c = canvas.Canvas(str(f), pagesize=A4)
    n = 0
    fim = "USO. COM REGISTRO NA ANVISA, LEGISLACAO VIGENTE."
    for pag in range(8):
        c.setFont("Helvetica", 6)
        _linha(c, 740, 760, ["ITEM", "CÓDIGO", "DESCRIÇÃO", "QUANT", "VALOR UNIT", "VALOR TOTAL"])
        y = 740
        if pag and pag % 2 == 0:           # continuação do item da página anterior
            _linha(c, y - 20, y, ["", "", fim, "", "", ""])
            y -= 20
        for _ in range(2):
            n += 1
            _linha(c, y - 30, y, [str(n), "928", f"Embalagem rolo {n} cm", "10", "R$ 2,00", "R$ 20,00"])
            y -= 30
        if pag % 2 == 1 and pag < 7:       # último item abre na página seguinte
            for x in COLS:
                c.line(x, y, x, 100)
        c.showPage()
    c.save()
    itens, orfas = extrair_por_celulas(f)
    assert [i.item for i in itens] == list(range(1, 17)) and orfas == 0
    assert sum(fim in i.descricao for i in itens) == 3


def test_cota_nao_herda_por_comeco_generico_de_descricao(monkeypatch):
    # OCR: duas descrições começam com o mesmo trecho genérico
    base = "externamente os dados de identificação procedência número do lote data"
    itens = [_item(n, f"PRODUTO {n}", "UN") for n in range(1, 3)] + [
        _item(10, base + " seringa 3 ml", "EMBALAGEM"), _item(11, base + " agulha 21G", "")]
    itens += [_item(n, f"OUTRO {n}") for n in range(20, 24)]
    _outra_tabela(monkeypatch, [])
    unidades.completar_de_outra_tabela(itens, "x.pdf")
    assert itens[3].unidade == ""
