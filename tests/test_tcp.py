"""Integração TCP em portas efêmeras com diretórios temporários."""

import time
import unittest
from concurrent.futures import ThreadPoolExecutor

from mini_redis.protocolo import bulk, codificar
from mini_redis.temporario import Instancia


class TesteTCP(unittest.TestCase):
    def setUp(self):
        self.lab = Instancia()
        self.addCleanup(self.lab.fechar)
        self.a = self.lab.cliente()

    def test_ping_e_chave_ausente(self):
        self.assertEqual(self.a.enviar("ping"), b"+PONG\r\n")
        self.assertEqual(self.a.enviar("GET", "falta"), b"$-1\r\n")

    def test_dois_clientes_e_valor_vazio(self):
        b = self.lab.cliente()
        self.assertEqual(self.a.enviar("set", "item", "produto"), b"+OK\r\n")
        self.assertEqual(b.enviar("GET", "item"), b"$7\r\nproduto\r\n")
        b.enviar("SET", "item", "")
        self.assertEqual(self.a.enviar("GET", "item"), b"$0\r\n\r\n")

    def test_expiracao_e_substituicao(self):
        self.a.enviar("SET", "a", "1", "PX", "350")
        self.assertEqual(self.a.enviar("GET", "a"), bulk(b"1"))
        self.a.enviar("SET", "b", "2", "PX", "350")
        self.a.enviar("SET", "b", "3")
        time.sleep(0.42)
        self.assertEqual(self.a.enviar("GET", "a"), bulk(None))
        self.assertEqual(self.a.enviar("GET", "b"), bulk(b"3"))

    def test_reinicio_do_processo(self):
        self.a.enviar("SET", "item", "produto")
        self.a.enviar("SET", "curta", "123", "PX", "300")
        self.a.enviar("SET", "longa", "456", "EX", "60")
        anterior = self.lab.pid
        self.lab.parar()
        time.sleep(0.4)
        self.lab.iniciar()
        b = self.lab.cliente()
        self.assertEqual(b.enviar("GET", "item"), bulk(b"produto"))
        self.assertEqual(b.enviar("GET", "curta"), bulk(None))
        self.assertEqual(b.enviar("GET", "longa"), bulk(b"456"))
        print(
            f"Reinicio verificado: PID {anterior} -> {self.lab.pid}. item=produto, curta=(nil), longa=456."
        )

    def test_comandos_invalidos(self):
        self.a.enviar("SET", "a", "original")
        for partes in [
            ("XYZ",),
            ("GET",),
            ("SET", "a"),
            ("SET", "a", "x", "EX", "0"),
            ("SET", "a", "x", "PX", "-2"),
            ("SET", "a", "x", "ABC", "5"),
        ]:
            self.assertTrue(self.a.enviar(*partes).startswith(b"-ERR"))
        self.assertEqual(self.a.enviar("GET", "a"), bulk(b"original"))

    def test_escrita_parcial_e_pipeline(self):
        b = self.lab.cliente()
        valor = "café\r\n🚀".encode()
        quadro = codificar("SET", "k", valor)
        self.a.sock.sendall(quadro[:-3])
        self.assertEqual(b.enviar("GET", "k"), bulk(None))
        self.a.sock.sendall(quadro[-3:] + codificar("GET", "k") + codificar("PING"))
        self.assertEqual(self.a.ler(), b"+OK\r\n")
        self.assertEqual(self.a.ler(), bulk(valor))
        self.assertEqual(self.a.ler(), b"+PONG\r\n")

    def test_protocolo_invalido(self):
        for pacote in [
            b"*0\r\n",
            b"*1\r\n$99999999\r\n",
            b"*1\r\n$1\r\nX!!",
            b"Z" * 600 + b"\r\n",
        ]:
            b = self.lab.cliente()
            b.sock.sendall(pacote)
            self.assertEqual(b.ler(), b"-ERR protocol error\r\n")
        self.assertEqual(self.a.enviar("PING"), b"+PONG\r\n")

    def test_oito_clientes(self):
        def ciclo(i):
            c = self.lab.cliente()
            for j in range(4):
                self.assertEqual(c.enviar("SET", str(i), str(j)), b"+OK\r\n")
                self.assertEqual(c.enviar("GET", str(i)), bulk(str(j).encode()))

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(ciclo, range(8)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
