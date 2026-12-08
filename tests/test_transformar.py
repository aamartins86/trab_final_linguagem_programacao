from pathlib import Path

import pandas as pd

from src.tasks.transformar import Transformar, _renovavel


def _preparar_raiz(tmp_path: Path) -> None:
    (tmp_path / "data" / "input").mkdir(parents=True)
    (tmp_path / "data" / "stage").mkdir(parents=True)


def test_siga_remove_duplicidade_e_converte_kw_para_mw(tmp_path: Path) -> None:
    _preparar_raiz(tmp_path)
    dados = pd.DataFrame(
        {
            "DatGeracaoConjuntoDados": ["10/12/2026", "10/12/2026"],
            "NomEmpreendimento": ["Usina A", "Usina A"],
            "CodCEG": ["CEG1", "CEG1"],
            "SigUFPrincipal": ["CE", "CE"],
            "SigTipoGeracao": ["UFV", "UFV"],
            "DscFaseUsina": ["Operação", "Operação"],
            "NomFonteCombustivel": ["Solar", "Solar"],
            "DatEntradaOperacao": ["01/01/2026", "01/01/2026"],
            "MdaPotenciaOutorgadaKw": ["1000,0", "1000,0"],
            "MdaPotenciaFiscalizadaKw": ["900,0", "900,0"],
            "DscMuninicpios": ["Fortaleza", "Fortaleza"],
        }
    )
    dados.to_csv(
        tmp_path / "data" / "input" / "siga-empreendimentos-geracao.csv",
        sep=";",
        index=False,
    )
    metricas = Transformar(tmp_path)._siga()
    saida = pd.read_csv(tmp_path / "data" / "stage" / "siga_empreendimentos.csv")
    assert metricas["duplicados"] == 1
    assert len(saida) == 1
    assert saida.loc[0, "potencia_outorgada_mw"] == 1.0
    assert bool(saida.loc[0, "renovavel"]) is True


def test_mmgd_remove_campos_pessoais(tmp_path: Path) -> None:
    _preparar_raiz(tmp_path)
    dados = pd.DataFrame(
        {
            "CodEmpreendimento": ["GD1"],
            "DthAtualizaCadastralEmpreend": ["01/02/2026"],
            "SigUF": ["CE"],
            "NomMunicipio": ["Fortaleza"],
            "DscFonteGeracao": ["Radiação solar"],
            "MdaPotenciaInstaladaKW": ["25,5"],
            "QtdUCRecebeCredito": [2],
            "NumCPFCNPJ": ["00000000000"],
            "NomTitularEmpreendimento": ["Pessoa Teste"],
        }
    )
    dados.to_csv(tmp_path / "data" / "input" / "mmgd.csv", sep=";", index=False)
    Transformar(tmp_path)._mmgd()
    saida = pd.read_csv(tmp_path / "data" / "stage" / "mmgd_empreendimentos.csv")
    assert "numcpfcnpj" not in saida.columns
    assert "nomtitularempreendimento" not in saida.columns
    assert saida.loc[0, "potencia_instalada_mw"] == 0.0255


def test_classifica_descricoes_oficiais_renovaveis() -> None:
    fontes = pd.Series(
        ["Cinética do vento", "Bagaço de Cana de Açúcar", "Licor Negro", "Gás Natural"]
    )
    assert _renovavel(fontes).tolist() == [True, True, True, False]
