from pathlib import Path

from src.utils.logger import configurar_logger, obter_logger


def test_logger_inclui_identificador_em_mensagens_do_logger_base(
    tmp_path: Path,
) -> None:
    configurar_logger(tmp_path, "execucao-teste")
    obter_logger().info("mensagem do decorator")
    conteudo = (tmp_path / "logs" / "execucao.log").read_text(encoding="utf-8")
    assert "[execucao=execucao-teste]" in conteudo
    assert "mensagem do decorator" in conteudo
