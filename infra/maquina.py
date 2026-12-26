import queue
import re
import socket
import subprocess as sp
import threading
import time

from alta_disponibilidade.config import PORTS, SENTS, VM, D


def abrir():
    if not (D / "pacote.tar").exists() or not (D / "dados.qcow2").exists():
        raise SystemExit("Execute python -m infra.preparar antes de iniciar a VM.")
    for port in PORTS + SENTS:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", port))
    (D / "parar").unlink(missing_ok=True)
    for p in PORTS:
        (D / f"voltar-{p}").unlink(missing_ok=True)
    net = "user,id=rede,restrict=on" + "".join(
        f",hostfwd=tcp:127.0.0.1:{p}-10.0.2.15:{p}" for p in PORTS + SENTS
    )
    cmd = [
        VM / "qemu/qemu-system-x86_64.exe",
        "-L",
        VM / "qemu/share",
        "-accel",
        "tcg",
        "-cpu",
        "max",
        "-m",
        "1024",
        "-smp",
        "1",
        "-netdev",
        net,
        "-device",
        "virtio-net-pci,netdev=rede",
        "-display",
        "none",
        "-monitor",
        "none",
        "-serial",
        "stdio",
        "-no-reboot",
        "-kernel",
        VM / "boot/vmlinuz-virt",
        "-initrd",
        VM / "boot/initramfs-virt",
        "-append",
        "modules=loop,squashfs,sd-mod,usb-storage,virtio_blk,virtio_net quiet noapic console=ttyS0,115200",
        "-cdrom",
        VM / "alpine.iso",
        "-drive",
        "file=dados.qcow2,if=virtio,format=qcow2",
        "-drive",
        "file=pacote.tar,if=virtio,format=raw,readonly=on",
    ]
    proc = sp.Popen(
        cmd, cwd=D, stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.STDOUT, bufsize=0
    )
    q = queue.Queue()

    def read():
        while True:
            b = proc.stdout.read(4096)
            q.put(b)
            if not b:
                break

    threading.Thread(target=read, daemon=True).start()

    def wait(end, timeout=120):
        buf = b""
        until = time.monotonic() + timeout
        while end not in buf:
            try:
                b = q.get(timeout=max(0.01, until - time.monotonic()))
            except queue.Empty:
                raise RuntimeError("Timeout " + repr(buf[-450:]))
            if not b:
                raise RuntimeError("VM parou " + repr(buf[-450:]))
            buf += b
        return buf

    def send(s):
        time.sleep(0.12)
        for b in (s + "\n").encode():
            proc.stdin.write(bytes([b]))
            time.sleep(0.006)

    def shell(s):
        send(s + "; echo FIM_$?''_LAB")
        data = wait(b"_LAB").decode("utf8", "replace").replace("\r", "")
        data = re.sub("[a-f0-9]{40,}", "[omitido]", data)
        print(data.strip(), flush=True)
        return "FIM_0_LAB" in data

    try:
        print("Iniciando VM PID", proc.pid, flush=True)
        wait(b"login:")
        send("root")
        wait(b"# ", 12)
        send("stty -echo; export PS1=''; echo INI''CIO")
        wait(b"INICIO", 10)
        if not shell("mkdir -p /opt && cd /opt && tar xf /dev/vdb"):
            raise RuntimeError("pacote")
        modo = "novo" if (D / "novo").exists() else "existente"
        if not shell("sh subir.sh " + modo):
            send("sync; poweroff")
            proc.wait(35)
            return
        (D / "novo").unlink(missing_ok=True)
        print("VM pronta", flush=True)
        while not (D / "parar").exists() and proc.poll() is None:
            for p in PORTS:
                pedido = D / f"voltar-{p}"
                if pedido.exists():
                    pedido.unlink()
                    shell(
                        f"su -s /bin/sh redis -c 'LD_LIBRARY_PATH=/opt /opt/redis-server /dados/{p}/redis.conf --daemonize yes'"
                    )
            if (D / "diagnostico").exists():
                (D / "diagnostico").unlink()
                shell("for i in /tmp/17*.log /tmp/27*.log; do tail -6 $i; done")
            time.sleep(0.4)
        if proc.poll() is None:
            shell("killall -TERM redis-server 2>/dev/null || true; sleep 3; sync")
            send("poweroff")
            proc.wait(45)
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Linux local para Redis e Sentinel")
    parser.add_argument("--parar", action="store_true")
    if parser.parse_args().parar:
        if not (D / "dados.qcow2").exists():
            parser.error("Sem VM preparada")
        (D / "parar").touch()
    else:
        abrir()
