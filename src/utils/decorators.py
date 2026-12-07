"""Decorators de observabilidade."""

from collections.abc import Callable
from functools import wraps
from time import perf_counter
from typing import Any, TypeVar, cast

from src.utils.logger import obter_logger

F = TypeVar("F", bound=Callable[..., Any])


def monitorar_execucao(funcao: F) -> F:
    """Registra início, término, duração e falhas, sem ocultar exceções."""

    @wraps(funcao)
    def wrapper(self: Any, *args: Any, **kwargs: Any) -> Any:
        logger = obter_logger()
        nome = getattr(self, "nome", self.__class__.__name__)
        inicio = perf_counter()
        logger.info("%s: INÍCIO", nome)
        try:
            resultado = funcao(self, *args, **kwargs)
            duracao = perf_counter() - inicio
            logger.info("%s: OK - %.3fs - métricas=%s", nome, duracao, resultado)
            return resultado
        except Exception:
            duracao = perf_counter() - inicio
            logger.exception("%s: ERRO - %.3fs", nome, duracao)
            raise

    return cast(F, wrapper)
