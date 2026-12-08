from pathlib import Path

import pandas as pd
import pytest

from src.utils.validadores import (
    DadosInvalidosError,
    data_iso,
    detectar_csv,
    localizar_coluna,
    nome_normalizado,
    numero_br,
    validar_arquivo,
)


def test_normaliza_nomes_com_acentos() -> None:
    assert nome_normalizado("Potência Instalada (kW)") == "potencia_instalada_kw"


def test_converte_numero_brasileiro() -> None:
    convertido = numero_br(pd.Series(["1.234,50", "10,25", None]))
    assert convertido.iloc[0] == pytest.approx(1234.5)
    assert convertido.iloc[1] == pytest.approx(10.25)
    assert pd.isna(convertido.iloc[2])


def test_converte_datas_iso_e_brasileira_sem_inverter_mes_e_dia() -> None:
    convertido = data_iso(pd.Series(["2026-12-01", "10/12/2026"]))
    assert convertido.tolist() == ["2026-12-01", "2026-12-10"]


def test_coluna_ausente_gera_erro() -> None:
    with pytest.raises(DadosInvalidosError, match="Coluna ausente"):
        localizar_coluna(["uf", "municipio"], "potencia")


def test_arquivo_vazio_gera_erro(tmp_path: Path) -> None:
    vazio = tmp_path / "vazio.csv"
    vazio.touch()
    with pytest.raises(DadosInvalidosError, match="vazio"):
        validar_arquivo(vazio)


def test_detecta_csv_ponto_e_virgula(tmp_path: Path) -> None:
    arquivo = tmp_path / "dados.csv"
    arquivo.write_text("a;b\n1;2\n", encoding="utf-8")
    _, separador = detectar_csv(arquivo)
    assert separador == ";"
