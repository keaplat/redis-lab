"""Caminhos privados do ambiente de alta disponibilidade."""

import json
import os
from pathlib import Path

home = Path(os.getenv("LOCALAPPDATA", Path.home() / ".local" / "share"))
D = Path(os.getenv("REDIS_LAB_DATA", home / "redis-lab" / "dados"))
VM = Path(os.getenv("REDIS_LAB_VM", home / "redis-lab" / "vm"))
PORTS = (17379, 17380, 17381)
SENTS = (27379, 27380, 27381)


def secrets():
    return json.loads((D / "senhas.json").read_text(encoding="utf-8"))
