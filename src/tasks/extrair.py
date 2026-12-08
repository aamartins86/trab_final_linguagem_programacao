"""Extração das fontes públicas da ANEEL."""

import csv
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.task import Task
from src.utils.decorators import monitorar_execucao
from src.utils.validadores import DadosInvalidosError, detectar_csv, validar_arquivo


class Extrair(Task):
    """Baixa arquivos oficiais, preserva os brutos e registra sua linhagem."""

    def __init__(self, raiz: Path, sessao: requests.Session | None = None) -> None:
        super().__init__(raiz)
        self.entrada = raiz / "data" / "input"
        self.config = raiz / "config" / "fontes.json"
        self.sessao = sessao or self._criar_sessao()

    @staticmethod
    def _criar_sessao() -> requests.Session:
        sessao = requests.Session()
        retry = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET",),
        )
        sessao.mount("https://", HTTPAdapter(max_retries=retry))
        sessao.headers["User-Agent"] = (
            "InteligenciaEnergeticaBrasileira/1.0 (projeto academico)"
        )
        return sessao

    def _baixar(self, fonte: dict[str, object]) -> Path:
        destino = self.entrada / str(fonte["arquivo"])
        if destino.exists() and destino.stat().st_size > 0:
            return destino
        parcial = destino.with_suffix(destino.suffix + ".part")
        with self.sessao.get(
            str(fonte["url"]), timeout=(15, 180), stream=True
        ) as resposta:
            resposta.raise_for_status()
            tipo = resposta.headers.get("content-type", "").lower()
            if "text/html" in tipo:
                raise DadosInvalidosError(
                    f"A fonte {fonte['nome']} devolveu HTML, não dados"
                )
            with parcial.open("wb") as arquivo:
                for bloco in resposta.iter_content(chunk_size=1024 * 1024):
                    if bloco:
                        arquivo.write(bloco)
        validar_arquivo(parcial)
        parcial.replace(destino)
        return destino

    def _extrair_zip(self, path: Path, nome_fonte: str) -> Path:
        try:
            with ZipFile(path) as zipado:
                candidatos = [
                    item
                    for item in zipado.infolist()
                    if not item.is_dir() and item.filename.lower().endswith(".csv")
                ]
                if not candidatos:
                    raise DadosInvalidosError(f"ZIP sem CSV: {path.name}")
                item = max(candidatos, key=lambda info: info.file_size)
                destino = self.entrada / f"{nome_fonte}.csv"
                with zipado.open(item) as origem, destino.open("wb") as saida:
                    while bloco := origem.read(1024 * 1024):
                        saida.write(bloco)
                return destino
        except BadZipFile as erro:
            raise DadosInvalidosError(f"ZIP inválido: {path.name}") from erro

    @staticmethod
    def _contar_linhas(path: Path) -> int:
        encoding, separador = detectar_csv(path)
        with path.open("r", encoding=encoding, errors="replace", newline="") as arquivo:
            leitor = csv.reader(arquivo, delimiter=separador)
            return max(sum(1 for _ in leitor) - 1, 0)

    @monitorar_execucao
    def executar(self) -> dict[str, object]:
        self.entrada.mkdir(parents=True, exist_ok=True)
        configuracao = json.loads(self.config.read_text(encoding="utf-8"))
        manifestos: list[dict[str, object]] = []
        total = 0
        for fonte in configuracao["fontes"]:
            bruto = self._baixar(fonte)
            csv_path = (
                self._extrair_zip(bruto, str(fonte["nome"]))
                if fonte["formato"] == "zip"
                else bruto
            )
            validar_arquivo(csv_path)
            registros = self._contar_linhas(csv_path)
            if registros == 0:
                raise DadosInvalidosError(f"Fonte vazia: {fonte['nome']}")
            total += registros
            manifestos.append(
                {
                    "fonte": fonte["nome"],
                    "url": fonte["url"],
                    "arquivo_bruto": bruto.name,
                    "arquivo_csv": csv_path.name,
                    "bytes": bruto.stat().st_size,
                    "registros": registros,
                }
            )
        minimo = int(configuracao["minimo_registros"])
        if total < minimo:
            raise DadosInvalidosError(
                f"Somente {total} registros; mínimo exigido: {minimo}"
            )
        (self.entrada / "manifesto_extracao.json").write_text(
            json.dumps(
                {"total_registros": total, "fontes": manifestos},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        return {"fontes": len(manifestos), "registros": total}
