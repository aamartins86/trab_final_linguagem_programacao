from pathlib import Path
from unittest.mock import Mock

import pytest
import requests

from src.tasks.extrair import Extrair


def test_timeout_de_download_e_repassado(tmp_path: Path) -> None:
    sessao = Mock()
    sessao.get.side_effect = requests.Timeout("tempo esgotado")
    tarefa = Extrair(tmp_path, sessao=sessao)
    tarefa.entrada.mkdir(parents=True)
    fonte = {
        "nome": "teste",
        "url": "https://example.invalid/dados.csv",
        "arquivo": "dados.csv",
    }
    with pytest.raises(requests.Timeout):
        tarefa._baixar(fonte)


def test_contagem_desconsidera_cabecalho(tmp_path: Path) -> None:
    arquivo = tmp_path / "dados.csv"
    arquivo.write_text("a;b\n1;2\n3;4\n", encoding="utf-8")
    assert Extrair._contar_linhas(arquivo) == 2
