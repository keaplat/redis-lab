"""Cliente TCP para um comando RESP por chamada."""

import socket
import sys

from . import HOST, PORT
from .protocolo import codificar


class Cliente:
    def __init__(self, porta=PORT):
        self.sock = socket.create_connection((HOST, porta), timeout=4)
        self.leitor = self.sock.makefile("rb")

    def ler(self):
        linha = self.leitor.readline(2048)
        if not linha.endswith(b"\r\n"):
            raise ConnectionError("Resposta incompleta")
        if linha.startswith(b"$") and linha != b"$-1\r\n":
            n = int(linha[1:])
            if not 0 <= n <= 65536:
                raise ValueError("Comprimento inválido")
            dados = self.leitor.read(n + 2)
            if len(dados) != n + 2 or not dados.endswith(b"\r\n"):
                raise ConnectionError("Valor incompleto")
            return linha + dados
        return linha

    def enviar(self, *args):
        self.sock.sendall(codificar(*args))
        return self.ler()

    def fechar(self):
        self.leitor.close()
        self.sock.close()


def mostrar(raw):
    if raw == b"$-1\r\n":
        return "(nil)"
    if raw.startswith(b"$"):
        return repr(raw.split(b"\r\n", 1)[1][:-2].decode(errors="replace"))
    return raw[1:-2].decode(errors="replace")


if __name__ == "__main__":
    try:
        cliente = Cliente()
    except OSError:
        sys.exit("Servidor local indisponível. Inicie python -m mini_redis.servidor")
    try:
        print(mostrar(cliente.enviar(*(sys.argv[1:] or ["PING"]))))
    finally:
        cliente.fechar()
