"""Prepara material local de demonstraÃ§Ã£o fora da pasta sincronizada."""

import hashlib
import io
import json
import os
import secrets as random
import shutil
import subprocess as sp
import tarfile
from pathlib import Path

from alta_disponibilidade.config import PORTS, SENTS, VM, D, secrets

HERE = Path(__file__).resolve().parent
exe = shutil.which("openssl") or str(
    Path(os.environ.get("ProgramFiles", "")) / "Git" / "usr" / "bin" / "openssl.exe"
)


def ssl(*a):
    sp.run([exe, *a], check=True, cwd=D, stdout=sp.DEVNULL)


def certs():
    if not (D / "ca.key").exists():
        ssl(
            "req",
            "-x509",
            "-newkey",
            "ec",
            "-pkeyopt",
            "ec_paramgen_curve:P-256",
            "-noenc",
            "-days",
            "365",
            "-keyout",
            "ca.key",
            "-out",
            "ca.crt",
            "-subj",
            "/CN=Redis Lab CA",
            "-addext",
            "basicConstraints=critical,CA:TRUE",
            "-addext",
            "keyUsage=critical,keyCertSign,cRLSign",
        )
    for who in ("node", "client"):
        if (D / f"{who}.crt").exists():
            continue
        ssl(
            "req",
            "-new",
            "-newkey",
            "ec",
            "-pkeyopt",
            "ec_paramgen_curve:P-256",
            "-noenc",
            "-keyout",
            who + ".key",
            "-out",
            who + ".csr",
            "-subj",
            "/CN=" + who,
        )
        ext = "basicConstraints=critical,CA:FALSE\nextendedKeyUsage=clientAuth\n"
        if who == "node":
            ext = "basicConstraints=critical,CA:FALSE\nextendedKeyUsage=serverAuth,clientAuth\nsubjectAltName=IP:127.0.0.1,IP:10.0.2.15\n"
        (D / "extensions.cnf").write_text(ext)
        ssl(
            "x509",
            "-req",
            "-in",
            who + ".csr",
            "-CA",
            "ca.crt",
            "-CAkey",
            "ca.key",
            "-CAcreateserial",
            "-days",
            "180",
            "-out",
            who + ".crt",
            "-extfile",
            "extensions.cnf",
        )


def preparar():
    if (D / "dados.qcow2").exists():
        raise SystemExit(
            "JÃ¡ existe um disco. Para reutilizÃ¡-lo, execute python -m infra.maquina."
        )
    if not (D / "redis-server").exists():
        raise SystemExit("Execute python -m infra.imagem antes de preparar o disco.")
    certs()
    if not (D / "senhas.json").exists():
        (D / "senhas.json").write_text(
            json.dumps(
                {
                    n: random.token_hex(24)
                    for n in ("loja", "repl", "monitor", "ops", "sent")
                }
            )
        )
    sec = secrets()

    def sha(r):
        return hashlib.sha256(sec[r].encode()).hexdigest()

    def config(p):
        comum = f"""bind 127.0.0.1 10.0.2.15
protected-mode yes
port 0
tls-port {p}
tls-cert-file /opt/node.crt
tls-key-file /opt/node.key
tls-ca-cert-file /opt/ca.crt
tls-auth-clients yes
tls-replication yes
tls-protocols "TLSv1.2 TLSv1.3"
daemonize no
dir /dados/{p}
logfile /tmp/{p}.log
pidfile /tmp/{p}.pid
"""
        if p in SENTS:
            return (
                comum
                + f"""requirepass {sec["sent"]}
sentinel announce-ip 127.0.0.1
sentinel announce-port {p}
sentinel monitor loja 127.0.0.1 17379 2
sentinel auth-user loja monitor
sentinel auth-pass loja {sec["monitor"]}
sentinel down-after-milliseconds loja 5000
sentinel failover-timeout loja 30000
sentinel parallel-syncs loja 1
"""
            )
        return (
            comum
            + f"""user default off
user loja on #{sha("loja")} ~loja:* -@all +ping +get +set +del +ttl +incr +expire +wait +client|setinfo
user repl on #{sha("repl")} -@all +ping +replconf +psync
user monitor on #{sha("monitor")} resetchannels &__sentinel__:hello -@all +multi +slaveof +replicaof +ping +exec +subscribe +config|rewrite +role +publish +info +client|setname +client|kill +script|kill
user ops on #{sha("ops")} -@all +ping +info +role +shutdown +client|setinfo
masteruser repl
masterauth {sec["repl"]}
replica-announce-ip 127.0.0.1
replica-announce-port {p}
replica-read-only yes
min-replicas-to-write 1
min-replicas-max-lag 10
repl-diskless-sync-delay 1
appendonly yes
appendfsync everysec
save 900 1
maxmemory 64mb
maxmemory-policy allkeys-lru
"""
            + ("replicaof 127.0.0.1 17379\n" if p != PORTS[0] else "")
        )

    with tarfile.open(D / "pacote.tar", "w", format=tarfile.USTAR_FORMAT) as t:

        def add(name, blob, mode=0o644):
            info = tarfile.TarInfo(name)
            info.size = len(blob)
            info.mode = mode
            t.addfile(info, io.BytesIO(blob))

        for n in (
            "redis-server",
            "redis-cli",
            "libgcc_s.so.1",
            "libstdc++.so.6.0.34",
            "libzstd.so.1.6.0",
            "ca.crt",
            "node.crt",
            "node.key",
        ):
            add(
                n,
                (D / n).read_bytes(),
                0o755
                if n.startswith("redis-")
                else 0o600
                if n.endswith(".key")
                else 0o644,
            )
        add("subir.sh", (HERE / "subir.sh").read_text(encoding="utf-8-sig").encode())
        for p in PORTS + SENTS:
            add(str(p) + ".conf", config(p).encode(), 0o600)
    if not (D / "dados.qcow2").exists():
        sp.run(
            [
                VM / "qemu/qemu-img.exe",
                "create",
                "-f",
                "qcow2",
                D / "dados.qcow2",
                "2G",
            ],
            check=True,
        )
        (D / "novo").touch()


if __name__ == "__main__":
    preparar()
