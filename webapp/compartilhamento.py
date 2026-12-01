"""Cópia das análises para uma pasta compartilhada (servidor da empresa).

Cada colaborador continua com o HBI e o histórico no próprio computador. Se
a pasta do servidor estiver configurada (tela "Pasta do servidor"), cada
análise concluída também é copiada para lá:

    <pasta do servidor>\\<Colaborador>\\2026-11\\2026-11-25 00h20 - <edital>\\
        <edital>.pdf
        <edital> - planilha.xlsx
        <edital> - espelho.pdf
        <edital> - relatorio.txt

e ganha uma linha no ``indice.csv`` da pasta do colaborador (abre no Excel).
Cada colaborador só grava na própria pasta: ninguém sobrescreve o trabalho
de outro, e não há banco de dados compartilhado para corromper.

O servidor fora do ar nunca derruba uma análise: ela fica salva no
computador, a tela avisa e oferece "Copiar de novo para o servidor".
"""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path

# Configuração desta instalação (fica na pasta de dados do HBI, ao lado do
# histórico; sobrevive às atualizações do programa).
CONFIG_PATH = Path(os.environ.get(
    "HBI_CONFIG_PATH",
    Path(os.environ.get("HBI_DATA_DIR", Path(__file__).resolve().parent.parent / "data" / "resultados")).parent
    / "config.json"))

_INVALIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _limpo(nome: str, limite: int = 90) -> str:
    """Nome válido de pasta/arquivo no Windows."""
    nome = _INVALIDOS.sub(" ", nome or "").strip(" .")
    nome = re.sub(r"\s+", " ", nome)
    return nome[:limite].strip(" .") or "sem nome"


def colaborador_padrao() -> str:
    return os.environ.get("USERNAME") or os.environ.get("USER") or "Colaborador"


def ler_config() -> dict:
    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cfg = {}
    cfg.setdefault("pasta_servidor", "")
    cfg.setdefault("colaborador", colaborador_padrao())
    if cfg.get("tema") not in TEMAS:
        cfg["tema"] = "claro"
    return cfg


TEMAS = ("claro", "escuro")


def _gravar(cfg: dict) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def salvar_config(pasta_servidor: str, colaborador: str) -> None:
    cfg = ler_config()  # preserva o tema e o que mais estiver gravado
    cfg.update({
        "pasta_servidor": pasta_servidor.strip(),
        "colaborador": _limpo(colaborador, 60) if colaborador.strip() else colaborador_padrao(),
    })
    _gravar(cfg)


def salvar_tema(tema: str) -> None:
    """Aparência da ferramenta neste computador (claro ou escuro)."""
    cfg = ler_config()
    cfg["tema"] = tema if tema in TEMAS else "claro"
    _gravar(cfg)


def ativo() -> bool:
    return bool(ler_config()["pasta_servidor"])


def testar_pasta(pasta_servidor: str, colaborador: str) -> str | None:
    """None se dá para gravar na pasta do colaborador; senão, o motivo."""
    if not pasta_servidor.strip():
        return None
    base = Path(pasta_servidor.strip())
    if not base.exists():
        return (f"A pasta \"{pasta_servidor}\" não foi encontrada. Confira o caminho e se o "
                "computador está conectado à rede da empresa.")
    alvo = base / _limpo(colaborador or colaborador_padrao(), 60)
    teste = alvo / f".hbi_teste_{uuid.uuid4().hex[:8]}"
    try:
        alvo.mkdir(parents=True, exist_ok=True)
        teste.write_text("ok", encoding="utf-8")
        teste.unlink()
    except OSError as exc:
        return f"Sem permissão para gravar em \"{alvo}\" ({exc.strerror or exc})."
    return None


def destino_da_analise(nome_edital: str, quando: datetime | None = None) -> Path | None:
    cfg = ler_config()
    if not cfg["pasta_servidor"]:
        return None
    quando = quando or datetime.now()
    base = Path(cfg["pasta_servidor"]) / _limpo(cfg["colaborador"], 60) / quando.strftime("%Y-%m")
    # nomes curtos: o Windows recusa caminhos com mais de 260 caracteres
    nome = _limpo(Path(nome_edital).stem, 60)
    pasta = base / f"{quando:%Y-%m-%d %Hh%M} - {nome}"
    k = 2
    while pasta.exists():                         # mesmo edital no mesmo minuto
        pasta = base / f"{quando:%Y-%m-%d %Hh%M} - {nome} ({k})"
        k += 1
    return pasta


def copiar_analise(pasta_local: Path, nome_edital: str, resumo: dict) -> dict:
    """Copia os arquivos de uma análise para o servidor.

    Devolve {"ok": True, "destino": ...}, {"ok": False, "erro": ...} ou {} se
    a pasta do servidor não está configurada. Nunca levanta exceção.
    """
    cfg = ler_config()
    if not cfg["pasta_servidor"]:
        return {}
    erro = testar_pasta(cfg["pasta_servidor"], cfg["colaborador"])
    if erro:
        return {"ok": False, "erro": erro}
    try:
        destino = destino_da_analise(nome_edital)
        destino.mkdir(parents=True)
        base = _limpo(Path(nome_edital).stem, 60)
        nomes = {"edital.pdf": f"{base}.pdf",
                 "planilha.xlsx": f"{base} - planilha.xlsx",
                 "espelho.pdf": f"{base} - espelho.pdf",
                 "relatorio.txt": f"{base} - relatorio.txt"}
        for origem, alvo in nomes.items():
            if (pasta_local / origem).exists():
                shutil.copy2(pasta_local / origem, destino / alvo)
        _registrar_no_indice(destino.parents[1], destino, nome_edital, resumo)
    except OSError as exc:
        return {"ok": False, "erro": f"Falha ao copiar para o servidor ({exc.strerror or exc})."}
    return {"ok": True, "destino": str(destino)}


_MODOS = {"completo": "Análise completa", "validacao": "Validação",
          "quantidades": "Só itens e quantidades"}


def _registrar_no_indice(pasta_colaborador: Path, destino: Path, nome: str, resumo: dict) -> None:
    """Uma linha por análise em <colaborador>\\indice.csv (separador ';', abre no Excel)."""
    indice = pasta_colaborador / "indice.csv"
    novo = not indice.exists()
    soma = resumo.get("soma")
    with open(indice, "a", newline="", encoding="utf-8-sig" if novo else "utf-8") as fh:
        w = csv.writer(fh, delimiter=";")
        if novo:
            w.writerow(["Data", "Edital", "Tipo de análise", "Veredito", "Itens",
                        "Valor (soma dos itens)", "Pasta"])
        w.writerow([
            datetime.now().strftime("%d/%m/%Y %H:%M"), nome,
            _MODOS.get(resumo.get("modo"), resumo.get("modo") or ""),
            (resumo.get("veredito") or "").upper().replace("_", "-"),
            "" if resumo.get("itens") is None else resumo["itens"],
            "" if soma is None else f"{soma:.2f}".replace(".", ","),
            destino.name,
        ])
