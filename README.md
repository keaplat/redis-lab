# Redis Lab

A small Python server lets you set a key, read it back, and watch it expire. A separate [Redis Sentinel experiment](docs/infra.md) measures how soon a replica can accept writes after the primary stops.

```sh
python -m mini_redis.servidor
# In another terminal
python -m mini_redis.cliente SET greeting hello EX 30
python -m mini_redis.cliente GET greeting
```

[See the results](docs/resultados.md)
