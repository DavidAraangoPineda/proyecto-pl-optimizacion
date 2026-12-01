"""Pruebas de ia/formular.py con un cliente de Gemini falso (no usan internet ni la clave)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ia.formular import ErrorFormulacion, Modelo, formular  # noqa: E402
from lp.model import parse_problem  # noqa: E402
from lp.solver import solve  # noqa: E402

ENUNCIADO_1 = ("Una empresa fabrica dos productos. Cada unidad del producto 1 deja 50 de ganancia y cada unidad del "
               "producto 2 deja 80. El producto 1 usa 2 horas de la máquina A y 1 hora de la máquina B; el producto 2 "
               "usa 1 hora de A y 3 de B. Hay 100 horas de A y 90 de B, y del producto 2 se venden a lo sumo 40.")

RESPUESTA_1 = {
    "es_problema_pl": True, "motivo": "", "titulo": "Mezcla de productos", "sentido": "max",
    "variables": [{"nombre": "x1", "significado": "unidades del producto 1"},
                  {"nombre": "x2", "significado": "unidades del producto 2"}],
    "objetivo": ["50", "80"],
    "restricciones": [
        {"coeficientes": ["2", "1"], "signo": "<=", "lado_derecho": "100", "significado": "horas de la máquina A"},
        {"coeficientes": ["1", "3"], "signo": "<=", "lado_derecho": "90", "significado": "horas de la máquina B"},
        {"coeficientes": ["0", "1"], "signo": "<=", "lado_derecho": "40", "significado": "demanda del producto 2"},
    ],
    "supuestos": ["Se pueden fabricar cantidades fraccionarias."],
}


class _Respuesta:
    def __init__(self, texto):
        self.output_text = texto


class ClienteFalso:
    """Imita client.interactions.create(...) y guarda la última petición."""

    def __init__(self, respuesta=None, error=None):
        self.respuesta, self.error, self.peticion = respuesta, error, None
        self.interactions = self

    def create(self, **peticion):
        self.peticion = peticion
        if self.error:
            raise self.error
        texto = self.respuesta if isinstance(self.respuesta, str) else json.dumps(self.respuesta)
        return _Respuesta(texto)


class ErrorSDK(Exception):
    def __init__(self, status_code, texto="error"):
        super().__init__(texto)
        self.status_code = status_code


def test_formula_el_ejemplo_1_y_se_resuelve_con_el_motor_propio():
    cliente = ClienteFalso(RESPUESTA_1)
    f = formular(ENUNCIADO_1, cliente=cliente)
    sentido, c, A, signos, b, nombre = f.problema_raw
    assert (sentido, c, signos, b) == ("max", ["50", "80"], ["≤", "≤", "≤"], ["100", "90", "40"])
    assert A == [["2", "1"], ["1", "3"], ["0", "1"]]
    assert f.variables[0] == ("x1", "unidades del producto 1") and f.restricciones[2] == "demanda del producto 2"
    sol = solve(parse_problem(*f.problema_raw))
    assert sol.x == [42, 16] and sol.z == 3380
    # la petición pide JSON con el esquema y lleva el enunciado
    formato = cliente.peticion["response_format"]
    assert formato["mime_type"] == "application/json" and formato["schema"] == Modelo.model_json_schema()
    assert ENUNCIADO_1 in cliente.peticion["input"]


def test_fracciones_decimales_y_lado_derecho_negativo():
    r = dict(RESPUESTA_1, sentido="min", objetivo=["1/3", "2.5"],
             restricciones=[{"coeficientes": ["-1", "-2"], "signo": ">=", "lado_derecho": "-4", "significado": "r"}])
    sentido, c, A, signos, b, _ = formular("algo", cliente=ClienteFalso(r)).problema_raw
    assert (sentido, c, signos, b) == ("min", ["1/3", "2.5"], ["≥"], ["-4"])


def test_dimensiones_inconsistentes_usan_la_validacion_propia():
    r = json.loads(json.dumps(RESPUESTA_1))
    r["restricciones"][0]["coeficientes"] = ["2"]
    with pytest.raises(ErrorFormulacion, match="Dimensiones inconsistentes"):
        formular("algo", cliente=ClienteFalso(r))


def test_valor_no_numerico():
    r = json.loads(json.dumps(RESPUESTA_1))
    r["objetivo"] = ["50 pesos", "80"]
    with pytest.raises(ErrorFormulacion, match="no numérico"):
        formular("algo", cliente=ClienteFalso(r))


def test_texto_que_no_es_un_problema_de_pl():
    r = dict(RESPUESTA_1, es_problema_pl=False, motivo="es una receta de cocina", variables=[], restricciones=[])
    with pytest.raises(ErrorFormulacion, match="receta de cocina"):
        formular("cómo hacer galletas", cliente=ClienteFalso(r))


def test_respuesta_que_no_es_json_valido():
    with pytest.raises(ErrorFormulacion, match="formato esperado"):
        formular("algo", cliente=ClienteFalso("esto no es json"))


@pytest.mark.parametrize("codigo, mensaje", [(429, "cuota gratuita"), (400, "error"), (403, "clave"),
                                             (500, "temporal"), (503, "alta demanda")])
def test_errores_del_servicio_con_mensaje_claro(codigo, mensaje):
    with pytest.raises(ErrorFormulacion, match=mensaje):
        formular("algo", cliente=ClienteFalso(error=ErrorSDK(codigo)))


def test_clave_invalida():
    with pytest.raises(ErrorFormulacion, match="clave"):
        formular("algo", cliente=ClienteFalso(error=ErrorSDK(400, "API key not valid. API_KEY_INVALID")))


def test_sin_clave_y_sin_texto():
    with pytest.raises(ErrorFormulacion, match="clave"):
        formular("un enunciado")
    with pytest.raises(ErrorFormulacion, match="Escriba"):
        formular("   ", cliente=ClienteFalso(RESPUESTA_1))


class ClienteSaturado(ClienteFalso):
    """El primer modelo responde 503 (saturado); el de respaldo funciona."""

    def __init__(self):
        super().__init__(RESPUESTA_1)
        self.modelos = []

    def create(self, **peticion):
        self.modelos.append(peticion["model"])
        if len(self.modelos) == 1:
            raise ErrorSDK(503, "high demand")
        return super().create(**peticion)


def test_si_el_modelo_esta_saturado_usa_el_de_respaldo_y_pone_tiempo_limite():
    from ia.formular import MODELO_POR_DEFECTO, MODELO_RESPALDO, TIEMPO_LIMITE
    cliente = ClienteSaturado()
    f = formular(ENUNCIADO_1, cliente=cliente)
    assert cliente.modelos == [MODELO_POR_DEFECTO, MODELO_RESPALDO]
    assert cliente.peticion["timeout"] == TIEMPO_LIMITE
    assert f.problema_raw[1] == ["50", "80"]
