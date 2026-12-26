"""Latência por comando em um servidor temporário, usando uma conexão persistente."""

import statistics
from time import perf_counter_ns

from .temporario import Instancia

if __name__ == "__main__":
    lab = Instancia()
    try:
        c = lab.cliente()
        print(
            "TCP local | 1 conexão persistente | 20 de aquecimento + 300 por comando | ms"
        )
        for comando, esperado in [
            (("SET", "item", "produto"), b"+OK\r\n"),
            (("GET", "item"), b"$7\r\nproduto\r\n"),
        ]:
            valores = []
            for i in range(320):
                inicio = perf_counter_ns()
                resposta = c.enviar(*comando)
                delta = (perf_counter_ns() - inicio) / 1e6
                if resposta != esperado:
                    raise RuntimeError(resposta)
                if i >= 20:
                    valores.append(delta)
            print(
                f"{comando[0]}   mediana {statistics.median(valores):.3f}   p95 {sorted(valores)[284]:.3f}"
            )
    finally:
        lab.fechar()
