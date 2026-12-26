import time
import uuid

from alta_disponibilidade.config import D

from .rede import conectar, estado, mapa, redis


def pronto(nos, votos, p):
    return bool(
        p
        and votos.count(p) == 3
        and any(
            n["tipo"] == "master" and n["porta"] == p and n["replicas"] == 2
            for n in nos
        )
        and sum(n.get("link") == "up" and n.get("origem") == p for n in nos) == 2
    )


def acl(p):
    try:
        conectar(p).get("fora:exemplo")
    except redis.exceptions.NoPermissionError:
        return True
    return False


def troca(relato=print):
    nos, votos, antigo = mapa()
    if not pronto(nos, votos, antigo):
        raise RuntimeError("Aguarde 2 réplicas conectadas e 3 Sentinels de acordo.")
    ref = uuid.uuid4().hex
    key = "loja:teste:" + ref
    with conectar(antigo).pipeline(transaction=False) as pipe:
        ok, copias = pipe.set(key, ref, ex=180).wait(2, 4000).execute()
    if not ok or copias != 2:
        raise RuntimeError(
            "Teste cancelado. As duas réplicas precisam confirmar a gravação."
        )
    relato(f"Chave de teste confirmada por {copias} réplicas. Parando {antigo}…")
    inicio = time.monotonic()
    novo = None
    try:
        try:
            conectar(antigo, "ops").execute_command("SHUTDOWN", "NOSAVE")
        except (redis.ConnectionError, redis.TimeoutError):
            pass
        while time.monotonic() - inicio < 55:
            nos, votos, p = mapa()
            if (
                p
                and p != antigo
                and any(n["tipo"] == "master" and n["porta"] == p for n in nos)
            ):
                if conectar(p).get(key) != ref:
                    raise RuntimeError("Chave de teste não recuperada")
                try:
                    with conectar(p).pipeline(transaction=False) as pipe:
                        ok, copias = (
                            pipe.set(key, "depois", ex=180).wait(1, 1500).execute()
                        )
                except redis.ResponseError as erro:
                    if "NOREPLICAS" not in str(
                        erro
                    ) and "enough good replicas" not in str(erro):
                        raise
                    time.sleep(0.5)
                    continue
                if not ok or not copias:
                    raise RuntimeError(
                        "A nova escrita ainda não foi confirmada por uma réplica."
                    )
                novo = p
                relato(
                    f"{p} assumiu em {time.monotonic() - inicio:.1f} s. Valor recuperado e validado."
                )
                break
            time.sleep(0.45)
        if not novo:
            raise RuntimeError("Tempo de eleição esgotado")
    finally:
        if estado(antigo)["tipo"] == "offline":
            (D / f"voltar-{antigo}").touch()
    for _ in range(60):
        nos, votos, p = mapa()
        if pronto(nos, votos, p) and p == novo:
            if not all(conectar(n["porta"]).get(key) == "depois" for n in nos):
                time.sleep(0.5)
                continue
            relato(
                f"{antigo} voltou como réplica. Nova escrita verificada nos três nós."
            )
            return
        time.sleep(0.75)
    raise RuntimeError("Verifique a reintegração do servidor anterior.")
