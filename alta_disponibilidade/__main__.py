"""Consultas e teste controlado de failover em uma VM local."""

import argparse

from .config import D
from .loja import comparar
from .operacoes import acl, troca
from .rede import mapa


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("acao", choices=["estado", "cache", "permissoes", "failover"])
    args = parser.parse_args()
    if not (D / "senhas.json").is_file():
        parser.error("Ambiente não preparado. Consulte docs/infra.md.")
    if args.acao == "failover":
        troca()
        return
    nos, votos, principal = mapa()
    for no in nos:
        print(
            no["porta"],
            {"master": "principal", "slave": "réplica", "offline": "sem resposta"}[
                no["tipo"]
            ],
            no.get("link", ""),
        )
    print("Sentinels:", votos)
    if not principal:
        raise SystemExit("Sem consenso sobre o principal.")
    if args.acao == "permissoes":
        if not acl(principal):
            raise SystemExit("A conta acessou uma chave fora do escopo.")
        print("Leitura fora do prefixo da loja bloqueada.")
    if args.acao == "cache":
        for origem, tempo, item in comparar():
            print(
                f"{origem}  {tempo:.2f} ms  {item['nome']}  R$ {item['centavos'] / 100:.2f}"
            )


if __name__ == "__main__":
    main()
