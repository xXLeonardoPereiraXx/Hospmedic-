"""Cópia das análises para a pasta do servidor (histórico continua local)."""
import importlib
import json


def _modulo(tmp_path, monkeypatch):
    monkeypatch.setenv("HBI_CONFIG_PATH", str(tmp_path / "config.json"))
    import webapp.compartilhamento as c
    return importlib.reload(c)


def _analise(pasta):
    pasta.mkdir(parents=True)
    for nome in ("edital.pdf", "planilha.xlsx", "espelho.pdf", "relatorio.txt"):
        (pasta / nome).write_text(nome, encoding="utf-8")
    return {"modo": "completo", "veredito": "revisar", "itens": 12, "soma": 1234.5}


def test_sem_configuracao_nao_copia(tmp_path, monkeypatch):
    c = _modulo(tmp_path, monkeypatch)
    assert c.copiar_analise(tmp_path / "x", "edital.pdf", {}) == {}


def test_copia_para_a_pasta_do_colaborador(tmp_path, monkeypatch):
    c = _modulo(tmp_path, monkeypatch)
    servidor = tmp_path / "servidor"
    servidor.mkdir()
    c.salvar_config(str(servidor), "Ana Souza")
    resumo = _analise(tmp_path / "local")
    nome = "26-11-2026 - 09 hrs - PE 43-2026 - Ourizona PR (GOV).pdf"
    r = c.copiar_analise(tmp_path / "local", nome, resumo)
    assert r["ok"]
    destino = __import__("pathlib").Path(r["destino"])
    assert destino.parents[1] == servidor / "Ana Souza"
    base = "26-11-2026 - 09 hrs - PE 43-2026 - Ourizona PR (GOV)"
    assert sorted(p.name for p in destino.iterdir()) == sorted([
        f"{base}.pdf", f"{base} - planilha.xlsx", f"{base} - espelho.pdf", f"{base} - relatorio.txt"])
    indice = (servidor / "Ana Souza" / "indice.csv").read_text(encoding="utf-8-sig")
    assert "Ourizona" in indice and "REVISAR" in indice and "1234,50" in indice
    # segunda análise do mesmo edital: pasta nova, índice com 2 linhas
    r2 = c.copiar_analise(tmp_path / "local", nome, resumo)
    assert r2["ok"] and r2["destino"] != r["destino"]
    assert len((servidor / "Ana Souza" / "indice.csv").read_text(encoding="utf-8-sig").splitlines()) == 3


def test_servidor_fora_do_ar_nao_derruba(tmp_path, monkeypatch):
    c = _modulo(tmp_path, monkeypatch)
    c.salvar_config(str(tmp_path / "nao_existe"), "Ana")
    r = c.copiar_analise(tmp_path / "local", "e.pdf", _analise(tmp_path / "local"))
    assert r["ok"] is False and "não foi encontrada" in r["erro"]


def test_nome_invalido_no_windows_vira_valido(tmp_path, monkeypatch):
    c = _modulo(tmp_path, monkeypatch)
    assert c._limpo('PE 1/2026: "Teste"?') == "PE 1 2026 Teste"
    c.salvar_config(str(tmp_path), "  ")
    assert json.loads((tmp_path / "config.json").read_text())["colaborador"]
