"""1.1.2 — segunda opinião das bordas sobre as descrições, critérios com
siglas soltas (ME/EPP) e fim do rótulo CONFIAVEL/REVISAR nas saídas."""
from hbi.models.edital import Edital, ItemEdital
from hbi.modules import edital_validator, info_edital
from hbi.modules.table_extractor import marcar_descricoes_divergentes

PRODUTOS = [
    "Agulha hipodérmica 40 x 12 mm descartável estéril caixa com 100 unidades",
    "Cateter intravenoso periférico calibre 14g com dispositivo de segurança",
    "Cateter intravenoso periférico calibre 16g com dispositivo de segurança",
    "Dosador oral cilíndrico bico com tampa de encaixe graduado 10 ml",
    "Equipo macrogotas com injetor lateral e filtro de ar bacteriológico",
    "Luva de procedimento nitrílica sem pó tamanho médio caixa com 100",
    "Seringa descartável 10 ml bico luer slip sem agulha estéril",
    "Sonda uretral número 10 estéril embalagem individual grau cirúrgico",
]


def _item(n, desc):
    return ItemEdital(item=n, descricao=desc, unidade="UN", quantidade=1,
                      valor_estimado=10, valor_total=10, pagina=1)


def _bordas():
    return [_item(n, d) for n, d in enumerate(PRODUTOS, 1)]


def test_descricoes_iguais_nao_alarmam():
    texto = _bordas()
    assert marcar_descricoes_divergentes(texto, _bordas()) == []
    assert not any(i.descricao_divergente for i in texto)


def test_fim_do_item_anterior_colado_no_comeco_e_marcado():
    # o padrão de Ponta Grossa antes da 1.1.1: cada descrição começa com o
    # fim da anterior; a semelhança geral continua alta (~0,9)
    texto = [_item(1, PRODUTOS[0])]
    for n in range(2, len(PRODUTOS) + 1):
        cauda = " ".join(PRODUTOS[n - 2].split()[-5:])
        texto.append(_item(n, f"{cauda} {PRODUTOS[n - 1]}"))
    marcados = marcar_descricoes_divergentes(texto, _bordas())
    assert [i.item for i in marcados] == list(range(2, len(PRODUTOS) + 1))
    d = Edital(origem="x.pdf", itens=texto).diagnostico_extracao()
    assert d["descricoes_divergentes"] == list(range(2, len(PRODUTOS) + 1))
    assert d["gate"] == "REVISAR"
    assert any("CONFERIR DESCRIÇÃO" in p for p in d["a_conferir"])


def test_descricao_no_item_errado_e_marcada():
    texto = [_item(n, PRODUTOS[n % len(PRODUTOS)]) for n in range(1, len(PRODUTOS) + 1)]
    assert len(marcar_descricoes_divergentes(texto, _bordas())) == len(PRODUTOS)


def test_um_caso_isolado_nao_alarma():
    # um desacordo solto costuma ser a célula (quebra de página) e não o texto
    texto = _bordas()
    texto[3] = _item(4, "Texto de outra coisa qualquer " + PRODUTOS[3])
    assert marcar_descricoes_divergentes(texto, _bordas()) == []


def test_bordas_que_mal_acharam_a_tabela_nao_opinam():
    texto = [_item(n, PRODUTOS[n % len(PRODUTOS)]) for n in range(1, len(PRODUTOS) + 1)]
    assert marcar_descricoes_divergentes(texto, _bordas()[:3]) == []


def test_tabela_repetida_compara_com_a_copia_mais_parecida():
    bordas = [_item(n, "Formulário de proposta " * 3) for n in range(1, 9)] + _bordas()
    assert marcar_descricoes_divergentes(_bordas(), bordas) == []


def _criterio(texto, nome):
    return next(c for c in edital_validator.validar(texto).criterios
                if c.nome.startswith(nome)).presente


def test_exclusivamente_por_meio_do_sistema_nao_e_exclusiva_me_epp():
    t = ("O licitante deverá encaminhar proposta, para um ou mais itens do objeto deste "
         "Edital, exclusivamente por meio do sistema eletrônico, até a data e horário.")
    assert not _criterio(t, "Exclusiva ME/EPP")
    assert _criterio("Licitação exclusiva para ME/EPP nos itens 1 a 10.", "Exclusiva ME/EPP")
    assert _criterio("Os itens 3 e 4 são exclusivos para ME e EPP.", "Exclusiva ME/EPP")


def test_regra_hipotetica_de_julgamento_nao_e_disputa_por_lote():
    t = ("CRITÉRIO DE JULGAMENTO: Menor preço por ITEM. 13.2.1 – Nas licitações cujo critério "
         "de julgamento seja de menor preço global ou por lote, as propostas para lote. "
         "13.2.2 – Independentemente de o julgamento ser por lote ou individual, a desclassificação.")
    assert not _criterio(t, "Disputa por lote")
    assert _criterio("CRITÉRIO DE JULGAMENTO: menor preço por lote.", "Disputa por lote")
    assert _criterio("O julgamento será por lote, conforme anexo.", "Disputa por lote")


def test_locais_secos_nao_e_preferencia_regional():
    t = ("O armazenamento das embalagens deve respeitar o limite máximo de empilhamento, "
         "ocorrendo em locais secos, arejados e isentos de umidade.")
    assert info_edital._local_regional(t) == {"local_regional": False}
    t2 = "Prioridade para ME e EPP locais ou regionais, nos termos do art. 48, § 3º."
    assert info_edital._local_regional(t2)["local_regional"]


def test_rotulo_do_gate_nao_aparece_no_relatorio():
    from hbi.services import report

    itens = [_item(n, d) for n, d in enumerate(PRODUTOS, 1)]
    itens[1].valor_total = 99            # conta que não fecha
    e = Edital(origem="x.pdf", itens=itens)
    txt = report.montar_relatorio(e)
    assert "CONFIAVEL" not in txt and "[REVISAR]" not in txt
    assert "LEITURA DOS ITENS" in txt and "1 item(ns) com quantidade" in txt


def test_rotulo_do_gate_nao_aparece_na_tela():
    from flask import render_template
    from webapp.app import app

    itens = [_item(n, d) for n, d in enumerate(PRODUTOS, 1)]
    d = Edital(origem="x.pdf", itens=itens).diagnostico_extracao()
    assert d["gate"] == "CONFIAVEL"          # calculado, mas não mostrado
    with app.test_request_context("/"):
        html = render_template("resultado.html", diag=d, arquivos={}, analise_id="x",
                               veredito="go", modo="completo", criterios=[], usuario="u")
    assert "CONFIAVEL" not in html and "Conferir na leitura" not in html
    d["a_conferir"] = ["A numeração dos itens tem lacunas"]
    with app.test_request_context("/"):
        html = render_template("resultado.html", diag=d, arquivos={}, analise_id="x",
                               veredito="go", modo="completo", criterios=[], usuario="u")
    assert "Conferir na leitura dos itens" in html and "lacunas" in html


# --- 1.1.3: tabela inteira repetida (TR + estudo técnico) -------------------
from hbi.modules.table_extractor import _uma_copia


def _tabela(n_itens, lote, fator=1.0):
    return [ItemEdital(item=n, descricao=f"Produto {n}", unidade="UN",
                       quantidade=n * fator, valor_estimado=2.0,
                       valor_total=2.0 * n * fator, pagina=1, lote=lote)
            for n in range(1, n_itens + 1)]


def test_tabela_repetida_identica_fica_uma_copia_sem_lote_falso():
    # Nossa Sra. das Graças PE 42/2026: 509 itens × 2; o leitor de células
    # chamava a segunda cópia de "lote 2"
    copia = _uma_copia(_tabela(12, 1) + _tabela(12, 2))
    assert copia is not None and len(copia) == 12
    assert {c.lote for c in copia} == {None}


def test_cota_principal_e_reservada_nao_sao_copias():
    # mesma numeração, quantidades diferentes: são tabelas diferentes
    assert _uma_copia(_tabela(12, 1) + _tabela(12, 2, fator=0.25)) is None


def test_lotes_pequenos_iguais_nao_viram_copia():
    assert _uma_copia(_tabela(5, 1) + _tabela(5, 2)) is None


def test_tabela_unica_nao_muda():
    assert _uma_copia(_tabela(30, None)) is None
