"""Validações e normalizações reutilizáveis."""

import re
import unicodedata
from pathlib import Path

import pandas as pd


class DadosInvalidosError(ValueError):
    """Indica que uma fonte não satisfaz o contrato mínimo."""


def nome_normalizado(valor: str) -> str:
    texto = unicodedata.normalize("NFKD", str(valor)).encode("ascii", "ignore").decode()
    return re.sub(r"_+", "_", re.sub(r"[^a-zA-Z0-9]+", "_", texto)).strip("_").lower()


def normalizar_colunas(quadro: pd.DataFrame) -> pd.DataFrame:
    quadro = quadro.copy()
    quadro.columns = [nome_normalizado(coluna) for coluna in quadro.columns]
    return quadro


def localizar_coluna(
    colunas: list[str], *candidatas: str, obrigatoria: bool = True
) -> str | None:
    normalizadas = {nome_normalizado(coluna): coluna for coluna in colunas}
    for candidata in candidatas:
        chave = nome_normalizado(candidata)
        if chave in normalizadas:
            return normalizadas[chave]
    if obrigatoria:
        raise DadosInvalidosError(
            f"Coluna ausente. Esperada uma de: {', '.join(candidatas)}"
        )
    return None


def validar_arquivo(path: Path) -> None:
    if not path.exists() or path.stat().st_size == 0:
        raise DadosInvalidosError(f"Arquivo ausente ou vazio: {path}")


def numero_br(valor: pd.Series) -> pd.Series:
    texto = valor.astype("string").str.strip()
    possui_virgula = texto.str.contains(",", regex=False, na=False)
    texto = texto.where(
        ~possui_virgula,
        texto.str.replace(".", "", regex=False).str.replace(",", ".", regex=False),
    )
    return pd.to_numeric(texto, errors="coerce")


def data_iso(valor: pd.Series) -> pd.Series:
    """Converte datas ISO ou brasileiras sem inverter mês e dia."""
    texto = valor.astype("string").str.strip()
    mascara_iso = texto.str.match(r"^\d{4}-\d{2}-\d{2}", na=False)
    resultado = pd.Series(pd.NaT, index=valor.index, dtype="datetime64[ns]")
    resultado.loc[mascara_iso] = pd.to_datetime(
        texto.loc[mascara_iso], format="mixed", errors="coerce", dayfirst=False
    )
    resultado.loc[~mascara_iso] = pd.to_datetime(
        texto.loc[~mascara_iso], format="mixed", errors="coerce", dayfirst=True
    )
    return resultado.dt.strftime("%Y-%m-%d")


def detectar_csv(path: Path) -> tuple[str, str]:
    """Detecta codificação e separador usando uma pequena amostra."""
    amostra = path.read_bytes()[:65_536]
    try:
        texto = amostra.decode("utf-8-sig")
        encoding = "utf-8-sig"
    except UnicodeDecodeError:
        texto = amostra.decode("latin-1")
        encoding = "latin-1"
    primeira = texto.splitlines()[0] if texto else ""
    separador = ";" if primeira.count(";") >= primeira.count(",") else ","
    return encoding, separador
