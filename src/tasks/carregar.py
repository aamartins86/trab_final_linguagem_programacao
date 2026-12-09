"""Carga das tabelas analíticas e geração do painel executivo."""

import shutil
from datetime import date
from pathlib import Path

import pandas as pd

from src.task import Task
from src.utils.decorators import monitorar_execucao
from src.utils.validadores import DadosInvalidosError, validar_arquivo


def _somar(serie: pd.Series) -> float:
    return float(pd.to_numeric(serie, errors="coerce").sum())


def _numero_br(valor: float, casas: int = 1) -> str:
    texto = f"{valor:,.{casas}f}"
    return texto.translate(str.maketrans({",": ".", ".": ","}))


def _gerar_painel_kpis(kpis: dict[str, float], destino: Path) -> None:
    """Gera um dashboard SVG leve, versionável e baseado nos dados da carga."""
    capacidade = kpis["capacidade_operacao_mw"]
    barras = [
        ("Capacidade centralizada em operação", capacidade, "#33d17a"),
        ("Capacidade em expansão", kpis["capacidade_construcao_mw"], "#ffb84d"),
        ("Geração distribuída", kpis["capacidade_mmgd_mw"], "#5ac8fa"),
    ]
    largura_maxima = 700
    maior = max(valor for _, valor, _ in barras)
    linhas_barras: list[str] = []
    for indice, (rotulo, valor, cor) in enumerate(barras):
        y = 390 + indice * 82
        largura = largura_maxima * valor / maior if maior else 0
        linhas_barras.extend(
            [
                f'<text x="70" y="{y}" class="bar-label">{rotulo}</text>',
                f'<text x="1170" y="{y}" text-anchor="end" class="bar-value">{_numero_br(valor)} MW</text>',
                f'<rect x="70" y="{y + 18}" width="{largura_maxima}" height="22" rx="11" fill="#1b304a"/>',
                f'<rect x="70" y="{y + 18}" width="{largura:.1f}" height="22" rx="11" fill="{cor}"/>',
            ]
        )

    cards = [
        (
            "MATRIZ RENOVÁVEL",
            f"{_numero_br(kpis['participacao_renovavel'], 2)}%",
            "da capacidade em operação",
        ),
        (
            "USINAS EM OPERAÇÃO",
            _numero_br(kpis["usinas_operacao"], 0),
            "empreendimentos SIGA",
        ),
        (
            "GERAÇÃO DISTRIBUÍDA",
            f"{_numero_br(kpis['empreendimentos_mmgd'] / 1_000_000, 2)} mi",
            "empreendimentos MMGD",
        ),
        (
            "UNIDADES BENEFICIADAS",
            f"{_numero_br(kpis['unidades_beneficiadas'] / 1_000_000, 2)} mi",
            "unidades consumidoras",
        ),
    ]
    linhas_cards: list[str] = []
    for indice, (titulo, valor, legenda) in enumerate(cards):
        x = 55 + indice * 300
        linhas_cards.extend(
            [
                f'<rect x="{x}" y="132" width="270" height="156" rx="18" fill="#10243b" stroke="#294966"/>',
                f'<text x="{x + 22}" y="166" class="card-title">{titulo}</text>',
                f'<text x="{x + 22}" y="224" class="card-value">{valor}</text>',
                f'<text x="{x + 22}" y="258" class="card-note">{legenda}</text>',
            ]
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720" role="img" aria-labelledby="title desc">
<title id="title">Visão executiva da energia brasileira</title>
<desc id="desc">Painel com participação renovável, usinas, geração distribuída, unidades beneficiadas e capacidades em megawatts.</desc>
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#071426"/><stop offset="1" stop-color="#0b2035"/></linearGradient></defs>
<style>
text {{ font-family: Inter, Segoe UI, Arial, sans-serif; fill: #eef7ff; }}
.eyebrow {{ font-size: 15px; font-weight: 700; letter-spacing: 3px; fill: #5ac8fa; }}
.title {{ font-size: 38px; font-weight: 750; }}
.subtitle {{ font-size: 17px; fill: #a9bfd3; }}
.card-title {{ font-size: 12px; font-weight: 700; letter-spacing: 1px; fill: #8fb1cc; }}
.card-value {{ font-size: 42px; font-weight: 750; }}
.card-note {{ font-size: 14px; fill: #a9bfd3; }}
.section {{ font-size: 17px; font-weight: 700; fill: #5ac8fa; }}
.bar-label {{ font-size: 16px; font-weight: 600; }}
.bar-value {{ font-size: 18px; font-weight: 700; }}
.footer {{ font-size: 13px; fill: #7896ad; }}
</style>
<rect width="1280" height="720" fill="url(#bg)"/>
<circle cx="1180" cy="70" r="120" fill="#123756" opacity=".55"/>
<text x="55" y="48" class="eyebrow">INTELIGÊNCIA ENERGÉTICA BRASILEIRA</text>
<text x="55" y="92" class="title">Visão executiva do setor elétrico</text>
<text x="55" y="119" class="subtitle">Snapshots oficiais SIGA e MMGD • capacidade não equivale à energia gerada</text>
{"".join(linhas_cards)}
<text x="70" y="344" class="section">CAPACIDADE COMPARADA</text>
{"".join(linhas_barras)}
<line x1="55" y1="673" x2="1225" y2="673" stroke="#294966"/>
<text x="55" y="701" class="footer">Fonte: ANEEL • SIGA e MMGD</text>
<text x="1225" y="701" text-anchor="end" class="footer">Valores em MW • processamento reproduzível em Python</text>
</svg>
"""
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(svg, encoding="utf-8")


class Carregar(Task):
    """Publica dimensões e fatos; apresenta KPIs em painel separado."""

    def __init__(self, raiz: Path) -> None:
        super().__init__(raiz)
        self.stage = raiz / "data" / "stage"
        self.resultado = raiz / "resultado"

    @staticmethod
    def _csv(df: pd.DataFrame, pasta: Path, nome: str) -> None:
        df.to_csv(pasta / nome, index=False, encoding="utf-8")

    def _agregar_mmgd(
        self,
    ) -> tuple[pd.DataFrame, dict[str, float], set[tuple[str, str]], set[str]]:
        path = self.stage / "mmgd_empreendimentos.csv"
        validar_arquivo(path)
        partes: list[pd.DataFrame] = []
        totais = {"empreendimentos": 0.0, "potencia_mw": 0.0, "unidades": 0.0}
        localidades: set[tuple[str, str]] = set()
        fontes: set[str] = set()
        for df in pd.read_csv(path, chunksize=100_000, low_memory=False):
            df["ano_conexao"] = pd.to_datetime(
                df.get("data_conexao"), errors="coerce"
            ).dt.year.astype("Int64")
            chaves = ["uf", "municipio", "fonte_energetica", "ano_conexao"]
            agregado = (
                df.groupby(chaves, dropna=False)
                .agg(
                    empreendimentos=("codigo_empreendimento", "nunique"),
                    potencia_instalada_mw=("potencia_instalada_mw", "sum"),
                    unidades_beneficiadas=("unidades_beneficiadas", "sum"),
                )
                .reset_index()
            )
            partes.append(agregado)
            totais["empreendimentos"] += float(df["codigo_empreendimento"].nunique())
            totais["potencia_mw"] += _somar(df["potencia_instalada_mw"])
            totais["unidades"] += _somar(df["unidades_beneficiadas"])
            localidades.update(
                (str(uf), str(mun))
                for uf, mun in zip(df["uf"], df["municipio"])
                if pd.notna(uf) and pd.notna(mun)
            )
            fontes.update(
                str(valor) for valor in df["fonte_energetica"].dropna().unique()
            )
        if not partes:
            raise DadosInvalidosError("Stage MMGD vazio")
        fato = (
            pd.concat(partes, ignore_index=True)
            .groupby(
                ["uf", "municipio", "fonte_energetica", "ano_conexao"],
                dropna=False,
                as_index=False,
            )
            .sum(numeric_only=True)
        )
        return fato, totais, localidades, fontes

    @monitorar_execucao
    def executar(self) -> dict[str, object]:
        siga_path = self.stage / "siga_empreendimentos.csv"
        validar_arquivo(siga_path)
        siga = pd.read_csv(siga_path, low_memory=False)
        if siga.empty:
            raise DadosInvalidosError("Stage SIGA vazio")
        fato_mmgd, totais_mmgd, localidades, fontes_mmgd = self._agregar_mmgd()

        temporaria = self.resultado / ".carga_tmp"
        if temporaria.exists():
            shutil.rmtree(temporaria)
        temporaria.mkdir(parents=True)

        operacao = (
            siga["fase"].astype("string").str.contains("opera", case=False, na=False)
        )
        construcao = (
            siga["fase"].astype("string").str.contains("constru", case=False, na=False)
        )
        ano_atual = date.today().year
        datas_operacao = pd.to_datetime(
            siga.get("data_entrada_operacao"), errors="coerce"
        )
        novas = datas_operacao.dt.year.eq(ano_atual)

        dim_empreendimento = siga[
            [
                "codigo_empreendimento",
                "nome_empreendimento",
                "uf",
                "municipio",
                "tipo_geracao",
                "fonte_energetica",
                "fase",
            ]
        ].copy()
        self._csv(dim_empreendimento, temporaria, "dim_empreendimento.csv")

        localidades.update(
            (str(uf), str(mun))
            for uf, mun in zip(siga["uf"], siga["municipio"])
            if pd.notna(uf) and pd.notna(mun)
        )
        dim_localidade = pd.DataFrame(sorted(localidades), columns=["uf", "municipio"])
        dim_localidade.insert(0, "id_localidade", range(1, len(dim_localidade) + 1))
        self._csv(dim_localidade, temporaria, "dim_localidade.csv")

        fontes = sorted(
            {str(v) for v in siga["fonte_energetica"].dropna().unique()} | fontes_mmgd
        )
        dim_fonte = pd.DataFrame({"fonte_energetica": fontes})
        dim_fonte.insert(0, "id_fonte", range(1, len(dim_fonte) + 1))
        self._csv(dim_fonte, temporaria, "dim_fonte_energetica.csv")

        inicio = (
            min(datas_operacao.dropna().min(), pd.Timestamp(f"{ano_atual}-01-01"))
            if datas_operacao.notna().any()
            else pd.Timestamp(f"{ano_atual}-01-01")
        )
        calendario = pd.DataFrame(
            {
                "data": pd.date_range(
                    inicio.normalize(), pd.Timestamp.today().normalize(), freq="D"
                )
            }
        )
        calendario["ano"] = calendario["data"].dt.year
        calendario["mes"] = calendario["data"].dt.month
        calendario["dia"] = calendario["data"].dt.day
        calendario["data"] = calendario["data"].dt.strftime("%Y-%m-%d")
        self._csv(calendario, temporaria, "dim_calendario.csv")

        fato_capacidade = siga[
            [
                "codigo_empreendimento",
                "data_referencia",
                "fase",
                "potencia_outorgada_mw",
                "potencia_fiscalizada_mw",
            ]
        ].copy()
        self._csv(fato_capacidade, temporaria, "fct_capacidade_instalada.csv")
        self._csv(fato_mmgd, temporaria, "fct_geracao_distribuida.csv")

        capacidade_operacao = _somar(siga.loc[operacao, "potencia_fiscalizada_mw"])
        capacidade_renovavel = _somar(
            siga.loc[
                operacao & siga["renovavel"].astype(bool), "potencia_fiscalizada_mw"
            ]
        )
        painel = {
            "capacidade_operacao_mw": capacidade_operacao,
            "participacao_renovavel": (
                100 * capacidade_renovavel / capacidade_operacao
                if capacidade_operacao
                else 0
            ),
            "usinas_operacao": float(
                siga.loc[operacao, "codigo_empreendimento"].nunique()
            ),
            "capacidade_mmgd_mw": totais_mmgd["potencia_mw"],
            "empreendimentos_mmgd": totais_mmgd["empreendimentos"],
            "unidades_beneficiadas": totais_mmgd["unidades"],
            "capacidade_construcao_mw": _somar(
                siga.loc[construcao, "potencia_outorgada_mw"]
            ),
        }
        _gerar_painel_kpis(
            painel, self.raiz / "kpi_visao_executiva.svg"
        )

        self.resultado.mkdir(parents=True, exist_ok=True)
        obsoletos = {
            "analise_expansao.csv",
            "analise_geografica.csv",
            "analise_matriz_eletrica.csv",
            "kpi_visao_executiva.csv",
            "qualidade_dados.csv",
        }
        for nome in obsoletos:
            (self.resultado / nome).unlink(missing_ok=True)
        for arquivo in temporaria.glob("*.csv"):
            arquivo.replace(self.resultado / arquivo.name)
        temporaria.rmdir()
        return {
            "tabelas": len(list(self.resultado.glob("*.csv"))),
            "painel": "kpi_visao_executiva.svg",
            "novas_usinas": int(novas.sum()),
        }
