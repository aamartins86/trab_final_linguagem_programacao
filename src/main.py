"""Ponto de entrada: execute com ``python src/main.py`` a partir da raiz."""

import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from src.pipeline import Pipeline
from src.tasks.carregar import Carregar
from src.tasks.extrair import Extrair
from src.tasks.transformar import Transformar
from src.utils.logger import configurar_logger


def main() -> int:
    execucao_id = f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:8]}"
    logger = configurar_logger(RAIZ, execucao_id)
    logger.info("Pipeline iniciado")
    pipeline = Pipeline([Extrair(RAIZ), Transformar(RAIZ), Carregar(RAIZ)])
    sucesso = pipeline.executar()
    logger.info("Pipeline finalizado - status=%s", "SUCESSO" if sucesso else "FALHA")
    return 0 if sucesso else 1


if __name__ == "__main__":
    raise SystemExit(main())
