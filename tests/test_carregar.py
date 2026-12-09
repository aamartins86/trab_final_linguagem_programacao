from pathlib import Path

from src.tasks.carregar import _gerar_painel_kpis


def test_gera_painel_svg_com_kpis_reais(tmp_path: Path) -> None:
    destino = tmp_path / "painel.svg"
    _gerar_painel_kpis(
        {
            "capacidade_operacao_mw": 221_328.233,
            "participacao_renovavel": 84.850018,
            "usinas_operacao": 22_853,
            "capacidade_mmgd_mw": 56_070.32304,
            "empreendimentos_mmgd": 4_851_317,
            "unidades_beneficiadas": 10_077_614,
            "capacidade_construcao_mw": 90_566.34081,
        },
        destino,
    )
    conteudo = destino.read_text(encoding="utf-8")
    assert conteudo.startswith("<svg")
    assert "84,85%" in conteudo
    assert "221.328,2 MW" in conteudo
    assert "4,85 mi" in conteudo
