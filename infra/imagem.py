"""Extrai somente os arquivos usados na VM a partir da imagem oficial linux/amd64."""

import hashlib
import io
import json
import tarfile
import urllib.request

from alta_disponibilidade.config import D

# redis:8.12.2-alpine3.23, plataforma linux/amd64
MANIFESTO = "sha256:784c64a831a6005c2f37c2a3442beb9713360aa91f4c8c89e85af2a0e8428c1d"
ARQUIVOS = {
    "usr/local/bin/redis-server",
    "usr/local/bin/redis-cli",
    "usr/lib/libstdc++.so.6.0.34",
    "usr/lib/libgcc_s.so.1",
    "usr/lib/libzstd.so.1.6.0",
}


def obter(tipo, digest, token):
    url = f"https://registry-1.docker.io/v2/library/redis/{tipo}/{digest}"
    pedido = urllib.request.Request(url)
    pedido.add_unredirected_header("Authorization", "Bearer " + token)
    if tipo == "manifests":
        pedido.add_header(
            "Accept",
            "application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json",
        )
    with urllib.request.urlopen(pedido, timeout=80) as resposta:
        conteudo = resposta.read()
    if "sha256:" + hashlib.sha256(conteudo).hexdigest() != digest:
        raise RuntimeError("O arquivo recebido não corresponde à versão fixada")
    return conteudo


def extrair():
    D.mkdir(parents=True, exist_ok=True)
    if (D / "dados.qcow2").exists():
        raise SystemExit("Ambiente já preparado. Use python -m infra.maquina.")
    url = "https://auth.docker.io/token?service=registry.docker.io&scope=repository:library/redis:pull"
    with urllib.request.urlopen(url, timeout=30) as resposta:
        token = json.load(resposta)["token"]
    manifesto = json.loads(obter("manifests", MANIFESTO, token))
    faltam = ARQUIVOS.copy()
    for camada in manifesto["layers"]:
        dados = obter("blobs", camada["digest"], token)
        with tarfile.open(fileobj=io.BytesIO(dados)) as tar:
            for item in tar:
                nome = item.name.removeprefix("./")
                if nome in faltam and item.isfile():
                    (D / nome.split("/")[-1]).write_bytes(tar.extractfile(item).read())
                    faltam.remove(nome)
        if not faltam:
            return
    raise RuntimeError(f"Arquivos ausentes: {sorted(faltam)}")


if __name__ == "__main__":
    extrair()
