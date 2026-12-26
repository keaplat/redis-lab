"""Instância isolada para testes e medições. Não usa o banco de trabalho."""

import subprocess
import sys
import tempfile
from pathlib import Path

from .cliente import Cliente

ROOT = Path(__file__).resolve().parents[1]


class Instancia:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "teste.sqlite3"
        self.conexoes = []
        self.iniciar()

    def iniciar(self):
        self.processo = subprocess.Popen(
            [
                sys.executable,
                "-u",
                "-m",
                "mini_redis.servidor",
                "--porta",
                "0",
                "--banco",
                str(self.db),
            ],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            text=True,
        )
        linha = self.processo.stdout.readline()
        if not linha.startswith("PRONTO "):
            raise RuntimeError("Falha ao subir instância de teste")
        self.porta = int(linha.split()[1].split(":")[1])
        self.pid = self.processo.pid

    def cliente(self):
        c = Cliente(self.porta)
        self.conexoes.append(c)
        return c

    def parar(self):
        for c in self.conexoes:
            c.fechar()
        self.conexoes.clear()
        self.processo.terminate()
        self.processo.wait(timeout=5)
        self.processo.stdout.close()

    def fechar(self):
        self.parar()
        self.tmp.cleanup()
