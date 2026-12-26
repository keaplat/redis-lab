"""Representação de comandos e respostas no protocolo RESP2."""


def bulk(valor):
    if valor is None:
        return b"$-1\r\n"
    return b"$%d\r\n" % len(valor) + valor + b"\r\n"


async def numero(leitor, prefixo, limite):
    linha = await leitor.readuntil(b"\r\n")
    n = linha[1:-2]
    if linha[:1] != prefixo or not n.isdigit() or len(n) > 8 or int(n) > limite:
        raise ValueError("cabecalho RESP")
    return int(n)


async def receber(leitor):
    # Uma mensagem TCP pode chegar em vários pedaços, ou junto com outra.
    quantidade = await numero(leitor, b"*", 16)
    if not quantidade:
        raise ValueError("comando vazio")
    partes = []
    for _ in range(quantidade):
        tamanho = await numero(leitor, b"$", 65536)
        dado = await leitor.readexactly(tamanho + 2)
        if not dado.endswith(b"\r\n"):
            raise ValueError("fim de argumento")
        partes.append(dado[:-2])
    return partes


def codificar(*args):
    return b"*%d\r\n" % len(args) + b"".join(
        bulk(s if isinstance(s, bytes) else s.encode()) for s in args
    )
