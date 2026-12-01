"""A versão aparece nas saídas (para saber qual HBI gerou cada arquivo)."""
import re

from hbi import __version__


def test_formato_da_versao():
    assert re.fullmatch(r"\d+\.\d+\.\d+", __version__)


def test_versao_no_health_e_na_tela():
    from webapp.app import app
    c = app.test_client()
    assert c.get("/health").get_json()["versao"] == __version__
    assert f"v{__version__}" in c.get("/login").get_data(as_text=True)
