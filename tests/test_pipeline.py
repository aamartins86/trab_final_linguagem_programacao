from pathlib import Path

from src.pipeline import Pipeline
from src.task import Task


class TarefaFalsa(Task):
    def __init__(
        self, raiz: Path, eventos: list[str], nome_evento: str, falhar: bool = False
    ):
        super().__init__(raiz)
        self.eventos = eventos
        self.nome_evento = nome_evento
        self.falhar = falhar

    def executar(self) -> dict[str, object]:
        self.eventos.append(self.nome_evento)
        if self.falhar:
            raise RuntimeError("falha esperada")
        return {}


def test_pipeline_executa_em_ordem(tmp_path: Path) -> None:
    eventos: list[str] = []
    pipeline = Pipeline(
        [TarefaFalsa(tmp_path, eventos, "a"), TarefaFalsa(tmp_path, eventos, "b")]
    )
    assert pipeline.executar() is True
    assert eventos == ["a", "b"]


def test_pipeline_interrompe_dependentes_apos_falha(tmp_path: Path) -> None:
    eventos: list[str] = []
    pipeline = Pipeline(
        [
            TarefaFalsa(tmp_path, eventos, "a", falhar=True),
            TarefaFalsa(tmp_path, eventos, "b"),
        ]
    )
    assert pipeline.executar() is False
    assert eventos == ["a"]
