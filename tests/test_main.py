import http.client
import json
import os
import threading
import unittest
from http.server import HTTPServer
from unittest.mock import patch

from app.main import estado_por_tiempo
from app.main import Manejador


class PruebasEstado(unittest.TestCase):
    def test_respuesta_rapida(self):
        self.assertEqual(estado_por_tiempo(200), "saludable")

    def test_limite_aceptable(self):
        self.assertEqual(estado_por_tiempo(500), "saludable")

    def test_respuesta_lenta(self):
        self.assertEqual(estado_por_tiempo(750), "revisar")

    def test_rechaza_tiempo_negativo(self):
        with self.assertRaises(ValueError):
            estado_por_tiempo(-1)

    def test_supera_limite_aceptable(self):
        self.assertEqual(
            estado_por_tiempo(501),
            "revisar"
        )


class PruebasSalud(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor = HTTPServer(("127.0.0.1", 0), Manejador)
        cls.hilo_servidor = threading.Thread(
            target=cls.servidor.serve_forever,
            daemon=True
        )
        cls.hilo_servidor.start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.hilo_servidor.join()
        cls.servidor.server_close()

    def solicitar(self, ruta):
        conexion = http.client.HTTPConnection(
            "127.0.0.1",
            self.servidor.server_port
        )
        conexion.request("GET", ruta)
        respuesta = conexion.getresponse()
        datos = json.loads(respuesta.read().decode("utf-8"))
        conexion.close()
        return respuesta.status, datos

    def test_salud_activo_si_false_o_variable_no_definida(self):
        with patch.dict(os.environ, {"MAINTENANCE_MODE": "false"}):
            estado_http, respuesta = self.solicitar("/salud")
            self.assertEqual(estado_http, 200)
            self.assertEqual(respuesta["estado"], "activo")

        with patch.dict(os.environ):
            os.environ.pop("MAINTENANCE_MODE", None)
            estado_http, respuesta = self.solicitar("/salud")
            self.assertEqual(estado_http, 200)
            self.assertEqual(respuesta["estado"], "activo")

    def test_salud_en_mantenimiento(self):
        with patch.dict(os.environ, {"MAINTENANCE_MODE": "true"}):
            estado_http, respuesta = self.solicitar("/salud")
            self.assertEqual(estado_http, 503)
            self.assertEqual(respuesta["estado"], "mantenimiento")

            estado_http, respuesta = self.solicitar("/")
            self.assertEqual(estado_http, 200)
            self.assertEqual(respuesta["estado"], "activo")

    def test_limite_predeterminado_version_1(self):
        with patch("app.main.APP_VERSION", "1.0"), patch.dict(os.environ):
            os.environ.pop("LIMITE_PEDIDOS", None)
            estado_http, respuesta = self.solicitar("/pedidos/limite")

        self.assertEqual(estado_http, 200)
        self.assertEqual(respuesta["limite_pedidos"], 10)

    def test_limite_predeterminado_version_2(self):
        with patch("app.main.APP_VERSION", "2.0"), patch.dict(os.environ):
            os.environ.pop("LIMITE_PEDIDOS", None)
            estado_http, respuesta = self.solicitar("/pedidos/limite")

        self.assertEqual(estado_http, 200)
        self.assertEqual(respuesta["limite_pedidos"], 20)

    def test_variable_de_entorno_prioritaria(self):
        with patch(
            "app.main.APP_VERSION",
            "2.0"
        ), patch.dict(os.environ, {"LIMITE_PEDIDOS": "35"}):
            estado_http, respuesta = self.solicitar("/pedidos/limite")

        self.assertEqual(estado_http, 200)
        self.assertEqual(respuesta["limite_pedidos"], 35)


if __name__ == "__main__":
    unittest.main()
