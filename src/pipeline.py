"""Orquestração sequencial do ETL."""

from src.task import Task
from src.utils.logger import obter_logger


class Pipeline:
    """Executa tarefas em ordem e interrompe o fluxo na primeira falha."""

    def __init__(self, tarefas: list[Task]) -> None:
        self.tarefas = tarefas

    def executar(self) -> bool:
        logger = obter_logger()
        for tarefa in self.tarefas:
            print(f"\nExecutando tarefa: {tarefa.nome}")
            try:
                tarefa.executar()
            except Exception as erro:  # noqa: BLE001 - fronteira do processo converte falha em exit code
                print(f"Tarefa {tarefa.nome} falhou: {erro}")
                logger.error("Pipeline interrompido em %s", tarefa.nome)
                return False
            print(f"Tarefa {tarefa.nome} finalizada com sucesso.")
        return True
