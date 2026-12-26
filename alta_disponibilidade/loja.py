"""Cache de catálogo. O preço oficial sempre vem da base da loja."""

import json
import sqlite3
import time

from alta_disponibilidade.config import D

from .rede import conectar, mapa, redis

CHAVE = "loja:catalogo:42"
TTL = 30


def origem():
    # Latência artificial de uma consulta a um serviço remoto.
    time.sleep(0.120)
    db = sqlite3.connect(D / "catalogo.sqlite3")
    try:
        db.execute(
            "CREATE TABLE IF NOT EXISTS catalogo (id INTEGER PRIMARY KEY, nome TEXT, centavos INTEGER)"
        )
        db.execute("INSERT OR IGNORE INTO catalogo VALUES(42,'Mochila Alpine',24990)")
        db.commit()
        nome, preco = db.execute(
            "SELECT nome,centavos FROM catalogo WHERE id=42"
        ).fetchone()
        return {"nome": nome, "centavos": preco}
    finally:
        db.close()


def consultar(porta):
    inicio = time.perf_counter()
    produto = None
    fonte = "ORIGEM"
    try:
        if not porta:
            raise redis.ConnectionError("sem consenso")
        c = conectar(porta)
        valor = c.get(CHAVE)
        if valor is None:
            produto = origem()
            c.set(CHAVE, json.dumps(produto), ex=TTL)
            fonte = "MISS"
        else:
            produto = json.loads(valor)
            fonte = "HIT"
    except (redis.RedisError, ValueError):
        if produto is None:
            produto = origem()
    return fonte, (time.perf_counter() - inicio) * 1000, produto


def comparar():
    _, _, p = mapa()
    if not p:
        raise RuntimeError("Sem consenso dos Sentinels")
    conectar(p).delete(CHAVE)
    return consultar(p), consultar(p)
