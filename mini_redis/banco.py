"""Valores em RAM com prazo absoluto em milissegundos e cópia em SQLite."""

import sqlite3
import time

from .protocolo import bulk


def agora():
    return time.time_ns() // 1_000_000


class Banco:
    def __init__(self, caminho):
        self.disco = sqlite3.connect(caminho, timeout=1)
        self.disco.execute(
            "CREATE TABLE IF NOT EXISTS itens (chave BLOB PRIMARY KEY, valor BLOB, prazo INTEGER)"
        )
        self.ram = {k: (v, t) for k, v, t in self.disco.execute("SELECT * FROM itens")}
        self.limpar()

    def limpar(self):
        agora_ms = agora()
        vencidas = [
            k for k, (_, t) in self.ram.items() if t is not None and t <= agora_ms
        ]
        if vencidas:
            with self.disco:
                self.disco.executemany(
                    "DELETE FROM itens WHERE chave=?", [(k,) for k in vencidas]
                )
            for k in vencidas:
                del self.ram[k]

    def executar(self, partes):
        comando, *args = partes
        comando = comando.upper()
        if comando == b"PING" and len(args) <= 1:
            return bulk(args[0]) if args else b"+PONG\r\n"
        if comando == b"GET" and len(args) == 1:
            valor, prazo = self.ram.get(args[0], (None, None))
            if prazo is not None and agora() >= prazo:
                return bulk(None)
            return bulk(valor)
        if comando == b"SET" and len(args) in (2, 4):
            chave, valor = args[:2]
            prazo = None
            if len(args) == 4:
                unidade, n = args[2].upper(), args[3]
                if unidade not in (b"EX", b"PX"):
                    return b"-ERR syntax error\r\n"
                if not n.isdigit() or len(n) > 15 or int(n) == 0:
                    return b"-ERR invalid expire time\r\n"
                prazo = agora() + int(n) * (1000 if unidade == b"EX" else 1)
            # Confirma primeiro a cópia durável. GET consulta apenas a RAM.
            with self.disco:
                self.disco.execute(
                    "INSERT OR REPLACE INTO itens VALUES (?,?,?)", (chave, valor, prazo)
                )
            self.ram[chave] = (valor, prazo)
            return b"+OK\r\n"
        if comando in (b"GET", b"PING", b"SET"):
            return b"-ERR wrong number of arguments\r\n"
        return b"-ERR unknown command\r\n"
