"""Servidor TCP local. Os comandos de uma conexão são executados em ordem."""

import argparse
import asyncio
import sqlite3
from pathlib import Path

from . import HOST, PORT
from .banco import Banco
from .protocolo import receber

DB = Path("dados") / "mini.sqlite3"


async def atender(banco, leitor, escritor):
    try:
        while True:
            try:
                partes = await asyncio.wait_for(receber(leitor), 300)
            except (ValueError, asyncio.LimitOverrunError):
                escritor.write(b"-ERR protocol error\r\n")
                await escritor.drain()
                break
            try:
                resposta = banco.executar(partes)
            except sqlite3.Error:
                resposta = b"-ERR storage failure\r\n"
            escritor.write(resposta)
            await escritor.drain()
    except (asyncio.IncompleteReadError, ConnectionError, TimeoutError):
        pass
    finally:
        escritor.close()


async def servir(porta=PORT, caminho=DB):
    async def cliente(r, w):
        await atender(banco, r, w)

    server = await asyncio.start_server(
        cliente, HOST, porta, limit=512, start_serving=False
    )
    async with server:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        banco = Banco(caminho)
        try:
            await server.start_serving()
            print(f"PRONTO {HOST}:{server.sockets[0].getsockname()[1]}", flush=True)
            while True:
                await asyncio.sleep(1)
                try:
                    banco.limpar()
                except sqlite3.Error:
                    print("Falha na limpeza do disco", flush=True)
        finally:
            banco.disco.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--porta", type=int, default=PORT)
    parser.add_argument("--banco", type=Path, default=DB)
    args = parser.parse_args()
    try:
        asyncio.run(servir(args.porta, args.banco))
    except KeyboardInterrupt:
        pass
