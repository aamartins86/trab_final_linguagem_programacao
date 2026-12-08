"""Limpeza e padronização dos dados extraídos."""

import json
from pathlib import Path

import pandas as pd

from src.task import Task
from src.utils.decorators import monitorar_execucao
from src.utils.validadores import (
    DadosInvalidosError,
    data_iso,
    detectar_csv,
    localizar_coluna,
    normalizar_colunas,
    numero_br,
    validar_arquivo,
)


def _renovavel(fonte: pd.Series) -> pd.Series:
    texto = (
        fonte.astype("string")
        .str.normalize("NFKD")
        .str.encode("ascii", errors="ignore")
        .str.decode("ascii")
        .str.lower()
    )
    padrao = (
        r"solar|fotovolta|eolica|vento|hidraul|biomassa|biogas|bagaco|licor negro|"
        r"lenha|casca de arroz|residuos florestais|residuos solidos urbanos|"
        r"carvao vegetal|capim elefante|oleos vegetais|etanol|mare"
    )
    return texto.str.contains(padrao, regex=True, na=False)


class Transformar(Task):
    """Cria camadas stage com esquema estável e sem dados pessoais."""

    def __init__(self, raiz: Path) -> None:
        super().__init__(raiz)
        self.entrada = raiz / "data" / "input"
        self.stage = raiz / "data" / "stage"

    @staticmethod
    def _ler(path: Path, **kwargs: object):
        encoding, sep = detectar_csv(path)
        return pd.read_csv(
            path,
            sep=sep,
            encoding=encoding,
            encoding_errors="replace",
            low_memory=False,
            **kwargs,
        )

    def _siga(self) -> dict[str, int]:
        origem = self.entrada / "siga-empreendimentos-geracao.csv"
        validar_arquivo(origem)
        df = normalizar_colunas(self._ler(origem))
        col = list(df.columns)
        mapa = {
            "data_referencia": localizar_coluna(col, "DatGeracaoConjuntoDados"),
            "nome_empreendimento": localizar_coluna(col, "NomEmpreendimento"),
            "codigo_empreendimento": localizar_coluna(col, "CodCEG", "IdeNucleoCEG"),
            "uf": localizar_coluna(col, "SigUFPrincipal"),
            "tipo_geracao": localizar_coluna(col, "SigTipoGeracao"),
            "fase": localizar_coluna(col, "DscFaseUsina"),
            "fonte_energetica": localizar_coluna(
                col, "NomFonteCombustivel", "DscFonteCombustivel"
            ),
            "data_entrada_operacao": localizar_coluna(
                col, "DatEntradaOperacao", obrigatoria=False
            ),
            "potencia_outorgada_kw": localizar_coluna(col, "MdaPotenciaOutorgadaKw"),
            "potencia_fiscalizada_kw": localizar_coluna(
                col, "MdaPotenciaFiscalizadaKw"
            ),
            "municipio": localizar_coluna(
                col, "DscMuninicpios", "DscMunicipios", obrigatoria=False
            ),
        }
        selecionadas = {destino: origem for destino, origem in mapa.items() if origem}
        saida = df[list(selecionadas.values())].rename(
            columns={v: k for k, v in selecionadas.items()}
        )
        antes = len(saida)
        saida = saida.drop_duplicates(subset=["codigo_empreendimento"], keep="last")
        for coluna in ("data_referencia", "data_entrada_operacao"):
            if coluna in saida:
                saida[coluna] = data_iso(saida[coluna])
        for coluna in ("potencia_outorgada_kw", "potencia_fiscalizada_kw"):
            saida[coluna] = numero_br(saida[coluna])
        saida["potencia_outorgada_mw"] = saida["potencia_outorgada_kw"] / 1000
        saida["potencia_fiscalizada_mw"] = saida["potencia_fiscalizada_kw"] / 1000
        saida["renovavel"] = _renovavel(saida["fonte_energetica"])
        rejeitados = int(saida["codigo_empreendimento"].isna().sum())
        saida = saida.dropna(subset=["codigo_empreendimento"])
        saida.to_csv(
            self.stage / "siga_empreendimentos.csv", index=False, encoding="utf-8"
        )
        return {
            "entrada": antes,
            "processados": len(saida),
            "duplicados": antes - len(saida) - rejeitados,
            "rejeitados": rejeitados,
        }

    def _mmgd(self) -> dict[str, int]:
        origem = self.entrada / "mmgd.csv"
        validar_arquivo(origem)
        destino = self.stage / "mmgd_empreendimentos.csv"
        entrada = processados = duplicados = rejeitados = 0
        primeira = True
        vistos: set[str] = set()
        for parte in self._ler(origem, chunksize=100_000):
            df = normalizar_colunas(parte)
            col = list(df.columns)
            mapa = {
                "data_referencia": localizar_coluna(
                    col, "DatGeracaoConjuntoDados", obrigatoria=False
                ),
                "codigo_empreendimento": localizar_coluna(
                    col, "CodEmpreendimento", "IdeNucleoCEG"
                ),
                "data_conexao": localizar_coluna(
                    col, "DthAtualizaCadastralEmpreend", "DatConexao", obrigatoria=False
                ),
                "uf": localizar_coluna(col, "SigUF"),
                "municipio": localizar_coluna(col, "NomMunicipio"),
                "codigo_municipio_ibge": localizar_coluna(
                    col, "CodMunicipioIbge", obrigatoria=False
                ),
                "fonte_energetica": localizar_coluna(
                    col, "DscFonteGeracao", "SigTipoGeracao"
                ),
                "potencia_instalada_kw": localizar_coluna(
                    col, "MdaPotenciaInstaladaKW"
                ),
                "unidades_beneficiadas": localizar_coluna(
                    col, "QtdUCRecebeCredito", obrigatoria=False
                ),
            }
            selecionadas = {d: o for d, o in mapa.items() if o}
            saida = df[list(selecionadas.values())].rename(
                columns={v: k for k, v in selecionadas.items()}
            )
            entrada += len(saida)
            codigos = saida["codigo_empreendimento"].astype("string")
            invalidos = codigos.isna() | codigos.str.strip().eq("")
            repetidos = codigos.isin(vistos) | codigos.duplicated(keep="first")
            rejeitados += int(invalidos.sum())
            duplicados += int((repetidos & ~invalidos).sum())
            saida = saida.loc[~invalidos & ~repetidos].copy()
            vistos.update(codigos.loc[~invalidos & ~repetidos].tolist())
            for coluna in ("data_referencia", "data_conexao"):
                if coluna in saida:
                    saida[coluna] = data_iso(saida[coluna])
            saida["potencia_instalada_kw"] = numero_br(saida["potencia_instalada_kw"])
            saida["potencia_instalada_mw"] = saida["potencia_instalada_kw"] / 1000
            if "unidades_beneficiadas" in saida:
                saida["unidades_beneficiadas"] = numero_br(
                    saida["unidades_beneficiadas"]
                )
            else:
                saida["unidades_beneficiadas"] = pd.NA
            saida["renovavel"] = _renovavel(saida["fonte_energetica"])
            saida.to_csv(
                destino,
                mode="w" if primeira else "a",
                header=primeira,
                index=False,
                encoding="utf-8",
            )
            primeira = False
            processados += len(saida)
        if primeira:
            raise DadosInvalidosError("MMGD não produziu registros válidos")
        return {
            "entrada": entrada,
            "processados": processados,
            "duplicados": duplicados,
            "rejeitados": rejeitados,
        }

    @monitorar_execucao
    def executar(self) -> dict[str, object]:
        self.stage.mkdir(parents=True, exist_ok=True)
        metricas = {"siga": self._siga(), "mmgd": self._mmgd()}
        (self.stage / "qualidade_transformacao.json").write_text(
            json.dumps(metricas, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return metricas
