# Resultados do laboratório

## Servidor em Python

Medição local com uma conexão TCP persistente e confirmação em SQLite a cada gravação. Valores em milissegundos, com 300 amostras por operação após aquecimento.

| Comando | Mediana | Percentil 95 |
|---|---:|---:|
| SET | 3,193 | 3,932 |
| GET | 0,093 | 0,131 |

A leitura consulta o dicionário na memória. A gravação espera pelo disco antes de devolver OK. A diferença inclui esse custo. Os tempos variam com a máquina e a carga. Não são resultados do Redis oficial.

## Loja com cache

O catálogo de demonstração guarda preços em centavos. Em uma execução, uma consulta com cache vazio levou 136 ms. A origem SQLite incluía 120 ms de espera artificial. A consulta seguinte encontrou a mesma mochila por R$ 249,90 em 5,1 ms no Redis. O preço ficou em cache por 30 segundos. Uma consulta da conta da loja fora do prefixo permitido foi recusada.

## Como foi verificada a troca de principal

```text
Antes                  Durante                    Depois
A  principal           A  indisponível            A  réplica de C
B  réplica de A        B  réplica de C            B  réplica de C
C  réplica de A        C  principal               C  principal
```

1. Uma escrita de teste em A foi confirmada pelas duas réplicas com WAIT.
2. Uma parada controlada interrompeu A. O prazo de detecção configurado era de cinco segundos.
3. Os Sentinels promoveram C. O cliente conferiu a chave anterior no novo principal, gravou um segundo valor e obteve confirmação de B.
4. Na volta, A anunciou temporariamente o papel antigo sem réplicas. Os Sentinels continuaram indicando C. A configuração exigia uma réplica conectada para aceitar gravações.
5. A passou a seguir C. A leitura do novo valor foi conferida em A, B e C.

| Ponto observado | Tempo após o observador detectar a indisponibilidade |
|---|---:|
| Leitura confirmada em C | 5,68 s |
| Escrita em C com confirmação de B | 5,69 s |
| Novo valor confirmado nos três processos | 19,67 s |

Uma medição separada, iniciada no pedido de parada, registrou 6,2 s até a validação do valor anterior em C. Os relógios começaram em momentos diferentes. Esses números representam uma execução local, sem garantia de disponibilidade ou perda zero.

## Limites

Redis replica de forma assíncrona. Confirmar uma chave de teste não garante que toda gravação sobreviveria a qualquer falha. Uma exclusão também pode chegar às réplicas. Para proteção contra perda física ou exclusão, seriam necessários domínios de falha independentes, backups e testes de restauração. Não foi realizado um teste de recuperação de desastre.
