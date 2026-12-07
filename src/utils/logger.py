"""Configuração centralizada dos logs do projeto."""

import logging
import sys
from pathlib import Path


class _ContextoExecucao(logging.Filter):
    def __init__(self, execucao_id: str) -> None:
        super().__init__()
        self.execucao_id = execucao_id

    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "execucao_id"):
            record.execucao_id = self.execucao_id
        return True


def configurar_logger(raiz: Path, execucao_id: str) -> logging.LoggerAdapter:
    logs = raiz / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("inteligencia_energetica")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    formato = logging.Formatter(
        "[%(asctime)s] [execucao=%(execucao_id)s] %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    arquivo = logging.FileHandler(logs / "execucao.log", encoding="utf-8")
    terminal = logging.StreamHandler(sys.stdout)
    contexto = _ContextoExecucao(execucao_id)
    arquivo.addFilter(contexto)
    terminal.addFilter(contexto)
    arquivo.setFormatter(formato)
    terminal.setFormatter(formato)
    logger.addHandler(arquivo)
    logger.addHandler(terminal)
    return logging.LoggerAdapter(logger, {"execucao_id": execucao_id})


def obter_logger() -> logging.Logger:
    return logging.getLogger("inteligencia_energetica")
