"""1.1.5 — engrenagem de configurações, tema claro/escuro e faixa da
análise em andamento (sair da tela de progresso não interrompe a análise)."""
import importlib
import time

import pytest


@pytest.fixture()
def cliente(tmp_path, monkeypatch):
    monkeypatch.setenv("HBI_MODO_DESKTOP", "1")
    monkeypatch.setenv("HBI_USUARIO_LOCAL", "Luiz")
    from webapp import compartilhamento
    monkeypatch.setattr(compartilhamento, "CONFIG_PATH", tmp_path / "config.json")
    from webapp import app as modulo
    modulo.app.config["TESTING"] = True
    with modulo.TAREFAS_LOCK:
        modulo.TAREFAS.clear()
    with modulo.app.test_client() as c:
        yield c, modulo


def test_engrenagem_no_topo_e_pagina_de_configuracoes(cliente):
    c, _ = cliente
    html = c.get("/").get_data(as_text=True)
    assert 'class="icone-config"' in html and 'title="Configurações"' in html
    assert ">Pasta do servidor<" not in html.split('class="topo"')[1].split("</div>\n</div>")[0]
    cfg = c.get("/configuracoes").get_data(as_text=True)
    assert "Aparência" in cfg and "Pasta do servidor" in cfg


def test_tema_escuro_vale_para_todas_as_telas_e_preserva_a_pasta(cliente):
    c, _ = cliente
    from webapp import compartilhamento
    compartilhamento.salvar_config(r"\\servidor\HBI", "Luiz")
    assert 'data-tema="claro"' in c.get("/").get_data(as_text=True)
    c.post("/configuracoes/tema", data={"tema": "escuro"})
    assert 'data-tema="escuro"' in c.get("/").get_data(as_text=True)
    assert 'data-tema="escuro"' in c.get("/configuracoes").get_data(as_text=True)
    assert compartilhamento.ler_config()["pasta_servidor"] == r"\\servidor\HBI"
    compartilhamento.salvar_config(r"\\outro\HBI", "Luiz")   # salvar a pasta não apaga o tema
    assert compartilhamento.ler_config()["tema"] == "escuro"


def test_tema_invalido_e_voltar_para_fora_sao_ignorados(cliente):
    c, _ = cliente
    r = c.post("/configuracoes/tema", data={"tema": "roxo", "voltar": "//site.com/x"})
    assert r.headers["Location"].endswith("/configuracoes")
    assert 'data-tema="claro"' in c.get("/").get_data(as_text=True)


def test_faixa_mostra_analise_em_andamento_e_some_depois_de_vista(cliente):
    c, m = cliente
    with m.TAREFAS_LOCK:
        m.TAREFAS["t1"] = {"estado": "processando", "etapa": "Lendo o PDF…",
                           "arquivo": "PE 35-2026 UEL.pdf", "usuario": "Luiz",
                           "modo": "completo", "criado_em": time.time()}
    html = c.get("/configuracoes").get_data(as_text=True)
    assert 'id="faixa-tarefa"' in html and "PE 35-2026 UEL.pdf" in html and "Acompanhar" in html
    # na própria tela de progresso a faixa não aparece
    assert 'id="faixa-tarefa"' not in c.get("/progresso/t1").get_data(as_text=True)
    with m.TAREFAS_LOCK:
        m.TAREFAS["t1"].update(estado="pronto", resultado={
            "relatorio": "", "diag": None, "veredito": "go", "analise_id": None})
    assert "Ver resultado" in c.get("/").get_data(as_text=True)
    c.get("/resultado/t1")
    assert 'id="faixa-tarefa"' not in c.get("/").get_data(as_text=True)


def test_faixa_nao_mostra_analise_de_outro_usuario(cliente):
    c, m = cliente
    with m.TAREFAS_LOCK:
        m.TAREFAS["t2"] = {"estado": "processando", "etapa": "", "arquivo": "x.pdf",
                           "usuario": "Outra", "modo": "completo", "criado_em": time.time()}
    assert 'id="faixa-tarefa"' not in c.get("/").get_data(as_text=True)


# --- 1.1.6 -------------------------------------------------------------------

def test_logo_leva_para_o_inicio_e_versao_fica_ao_lado_do_hbi(cliente):
    c, m = cliente
    html = c.get("/configuracoes").get_data(as_text=True)
    topo = html.split('class="topo"')[1].split('class="sessao"')[0]
    assert 'class="marca" href="/"' in topo
    assert "Bid Intelligence" not in topo
    assert f"v{m.VERSAO_HBI}" in topo                       # versão ao lado do HBI
    sessao = html.split('class="sessao"')[1].split("</div>")[0]
    assert "v" + m.VERSAO_HBI not in sessao                 # e não mais junto do usuário


def test_tela_inicial_sem_texto_do_i_e_com_dica_de_varios_pdfs(cliente):
    c, _ = cliente
    html = c.get("/").get_data(as_text=True)
    assert "Passe o mouse" not in html
    assert "um ou vários PDFs" in html and "histórico separado" in html
