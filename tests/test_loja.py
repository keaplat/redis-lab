"""Cenários de alta disponibilidade sem abrir sockets nem iniciar a máquina virtual."""

import unittest
from importlib.util import find_spec
from unittest.mock import MagicMock, patch

if find_spec("redis"):
    from alta_disponibilidade import loja, operacoes


def topologia(p):
    nos = [{"porta": p, "tipo": "master", "replicas": 2}]
    for outra in (17379, 17380, 17381):
        if outra != p:
            nos.append({"porta": outra, "tipo": "slave", "link": "up", "origem": p})
    return nos, [p] * 3, p


@unittest.skipUnless(
    find_spec("redis"), "Para os testes de Sentinel, instale requirements.txt"
)
class TesteLoja(unittest.TestCase):
    def test_cache_miss_e_hit(self):
        preco = {"nome": "Mochila", "centavos": 24990}
        with (
            patch.object(loja, "conectar") as conectar,
            patch.object(loja, "origem", return_value=preco) as origem,
        ):
            cliente = conectar.return_value
            cliente.get.side_effect = [None, '{"nome":"Mochila","centavos":24990}']
            self.assertEqual(loja.consultar(17379)[0], "MISS")
            self.assertEqual(loja.consultar(17379)[0], "HIT")
            origem.assert_called_once()
            cliente.set.assert_called_once()
            self.assertEqual(cliente.set.call_args.kwargs["ex"], 30)

    def test_sem_consenso_busca_na_origem(self):
        with patch.object(loja, "origem", return_value={"centavos": 24990}):
            fonte, _, item = loja.consultar(None)
            self.assertEqual((fonte, item["centavos"]), ("ORIGEM", 24990))

    def test_recusa_troca_sem_duas_confirmacoes(self):
        with (
            patch.object(operacoes, "mapa", return_value=topologia(17379)),
            patch.object(operacoes, "conectar") as conectar,
        ):
            cliente = conectar.return_value
            pipe = cliente.pipeline.return_value.__enter__.return_value
            pipe.set.return_value.wait.return_value.execute.return_value = (True, 1)
            with self.assertRaisesRegex(RuntimeError, "cancelado"):
                operacoes.troca()
            cliente.execute_command.assert_not_called()

    def test_promocao_e_verificacao_final(self):
        cliente = MagicMock()
        pipe = cliente.pipeline.return_value.__enter__.return_value
        pipe.set.return_value.wait.return_value.execute.side_effect = [
            (True, 2),
            (True, 1),
        ]
        cliente.get.side_effect = ["ref", "depois", "depois", "depois"]
        with (
            patch.object(
                operacoes,
                "mapa",
                side_effect=[topologia(p) for p in (17379, 17381, 17381)],
            ),
            patch.object(operacoes, "conectar", return_value=cliente),
            patch.object(operacoes, "estado", return_value={"tipo": "offline"}),
            patch.object(operacoes, "D") as pasta,
            patch.object(operacoes.uuid, "uuid4") as uid,
        ):
            uid.return_value.hex = "ref"
            saida = []
            operacoes.troca(saida.append)
            cliente.execute_command.assert_called_once_with("SHUTDOWN", "NOSAVE")
            pasta.__truediv__.assert_called_once_with("voltar-17379")
            self.assertIn("17381", saida[1])
            self.assertIn("três nós", saida[-1])
