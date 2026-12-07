"""Contrato comum para as etapas do pipeline."""

from abc import ABC, abstractmethod
from pathlib import Path


class Task(ABC):
    """Representa uma etapa executável do ETL."""

    def __init__(self, raiz: Path) -> None:
        self.raiz = raiz

    @property
    def nome(self) -> str:
        return self.__class__.__name__

    @abstractmethod
    def executar(self) -> dict[str, object]:
        """Executa a etapa e devolve métricas para observabilidade."""
