import functools
from concurrent.futures import ThreadPoolExecutor

import redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from alta_disponibilidade.config import PORTS, SENTS, D, secrets


@functools.lru_cache(maxsize=32)
def conectar(p, user="loja"):
    return redis.Redis(
        host="127.0.0.1",
        port=p,
        username=None if user == "sent" else user,
        password=secrets()[user],
        ssl=True,
        ssl_certfile=str(D / "client.crt"),
        ssl_keyfile=str(D / "client.key"),
        ssl_ca_certs=str(D / "ca.crt"),
        ssl_check_hostname=True,
        socket_timeout=6,
        socket_connect_timeout=1.5,
        decode_responses=True,
        protocol=2,
        retry=Retry(NoBackoff(), 0),
        max_connections=12,
    )


def voto(p):
    try:
        r = conectar(p, "sent").execute_command(
            "SENTINEL", "get-master-addr-by-name", "loja"
        )
        if r and r[0] == "127.0.0.1" and int(r[1]) in PORTS:
            return int(r[1])
    except redis.RedisError:
        pass
    return None


def estado(p):
    try:
        info = conectar(p, "ops").info("replication")
        return {
            "porta": p,
            "tipo": info["role"],
            "replicas": info.get("connected_slaves", 0),
            "link": info.get("master_link_status", ""),
            "origem": info.get("master_port"),
        }
    except redis.RedisError:
        return {"porta": p, "tipo": "offline"}


pool = ThreadPoolExecutor(max_workers=8)


def mapa():
    futures = [pool.submit(estado, p) for p in PORTS] + [
        pool.submit(voto, p) for p in SENTS
    ]
    resultado = [f.result() for f in futures]
    votos = resultado[3:]
    lider = next((p for p in PORTS if votos.count(p) >= 2), None)
    return resultado[:3], votos, lider
