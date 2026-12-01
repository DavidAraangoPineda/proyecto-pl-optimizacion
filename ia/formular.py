"""Formula un problema de programación lineal a partir de un enunciado en palabras, con Google Gemini.

La IA solo PROPONE el modelo (sentido, coeficientes, signos y lados derechos). El usuario lo revisa en la
tabla de la aplicación y lo resuelve el motor propio (lp/). Todo lo que devuelve la IA pasa por la misma
validación que lo escrito a mano (lp.model.parse_problem).

Uso:
    f = formular("Una fábrica produce mesas y sillas...", clave="...")
    f.problema_raw   # (sentido, c, A, signos, b, nombre) en el formato de la tabla de la app
"""
from dataclasses import dataclass, field
from typing import List, Literal

from pydantic import BaseModel, Field, ValidationError as ErrorEsquema

from lp.model import SIGN_LABEL, ValidationError, parse_problem

MODELO_POR_DEFECTO = "gemini-3.5-flash-lite"  # plan gratis de Google AI Studio: rápido y suficiente para formular
MODELO_RESPALDO = "gemini-3.8-flash"           # también gratis; se usa si el primero está saturado o no responde
TIEMPO_LIMITE = 45                             # segundos por intento: nunca se queda «formulando» indefinidamente
MAX_CARACTERES = 6000                          # un enunciado de ejercicio cabe de sobra


# ---------------------------------------------------------------- esquema de la respuesta

class Variable(BaseModel):
    nombre: str = Field(description="Nombre en la app: x1, x2, x3... en orden.")
    significado: str = Field(description="Qué representa, con unidades. Ej.: 'número de mesas por semana'.")


class Restriccion(BaseModel):
    coeficientes: List[str] = Field(description="Un coeficiente por variable, en el orden de 'variables'. "
                                                "0 si la variable no aparece. Números como texto: '3', '2.5', '1/3', '-4'.")
    signo: Literal["<=", ">=", "="]
    lado_derecho: str = Field(description="Número como texto; puede ser negativo.")
    significado: str = Field(description="Qué limita esta restricción, en palabras. Ej.: 'horas de carpintería'.")


class Modelo(BaseModel):
    es_problema_pl: bool = Field(description="false si el texto no describe un problema de programación lineal.")
    motivo: str = Field(description="Si es_problema_pl es false, por qué. Si no, cadena vacía.")
    titulo: str = Field(description="Título corto del problema, máximo 60 caracteres.")
    sentido: Literal["max", "min"]
    variables: List[Variable]
    objetivo: List[str] = Field(description="Coeficientes de la función objetivo, uno por variable, como texto.")
    restricciones: List[Restriccion]
    supuestos: List[str] = Field(description="Supuestos o interpretaciones hechos al formular, en frases cortas.")


INSTRUCCIONES = """Eres un asistente de un curso de Investigación de Operaciones. Formula el siguiente
enunciado como un problema de programación lineal y responde SOLO con el JSON del esquema.

Reglas:
- Define las variables de decisión como x1, x2, x3, ... (en ese orden) y explica qué representa cada una, con unidades.
- Todas las variables son no negativas: NO agregues las restricciones x >= 0, la aplicación ya las supone.
- Cada restricción lleva exactamente un coeficiente por variable, en el mismo orden (0 si no aparece).
- Usa números exactos como texto: enteros, decimales con punto ('2.5') o fracciones ('1/3'). Sin unidades ni símbolos.
- Usa unidades coherentes (por ejemplo, convierte minutos a horas si el recurso está en horas).
- "al menos", "como mínimo" o "no menos de" -> ">="; "a lo sumo", "como máximo" o "no más de" -> "<="; "exactamente" -> "=".
- Escribe en "supuestos" toda interpretación que hiciste y que el enunciado no dice explícitamente.
- Si el texto no describe un problema de programación lineal, pon es_problema_pl = false, explica el motivo y deja las listas vacías.
- Responde en español.

Enunciado:
"""


@dataclass
class Formulacion:
    """Modelo propuesto por la IA, listo para cargarse en la tabla de la aplicación."""
    problema_raw: tuple                     # (sentido, c, A, signos, b, nombre): argumentos de _load_raw en app.py
    titulo: str
    variables: list = field(default_factory=list)       # [(nombre, significado)]
    restricciones: list = field(default_factory=list)   # [significado de R1, R2, ...]
    supuestos: list = field(default_factory=list)


class ErrorFormulacion(Exception):
    """Error con un mensaje claro para mostrar al usuario."""


# ---------------------------------------------------------------- llamada a Gemini

def _cliente_gemini(clave):
    from google import genai          # import diferido: la app funciona aunque el paquete no esté instalado
    return genai.Client(api_key=clave)


def _mensaje_de_error(e):
    """Traduce los errores del SDK de Gemini a mensajes para el usuario."""
    codigo = getattr(e, "status_code", None) or getattr(e, "code", None)
    texto = str(e)
    if codigo == 429:
        return ("Se agotó la cuota gratuita de Gemini por ahora (límite por minuto o por día). "
                "Espere un momento e intente de nuevo.")
    if codigo in (401, 403) or "API_KEY_INVALID" in texto or "API key not valid" in texto:
        return "La clave de Gemini no es válida o no tiene permiso. Revise GEMINI_API_KEY en los secretos."
    if codigo == 503 or "high demand" in texto:
        return "Gemini está con alta demanda en este momento. Intente de nuevo en unos minutos."
    if type(e).__name__ in ("APITimeoutError", "ReadTimeout", "TimeoutException"):
        return "Gemini tardó demasiado en responder. Intente de nuevo en unos minutos."
    if codigo == 404:
        return "El modelo de Gemini configurado no existe o no está disponible para esta clave."
    if type(e).__name__ in ("APIConnectionError", "ConnectError", "ConnectTimeout"):
        return "No se pudo conectar con Gemini. Revise la conexión a internet e intente de nuevo."
    if codigo and codigo >= 500:
        return "El servicio de Gemini tuvo un error temporal. Intente de nuevo en unos segundos."
    return f"Gemini devolvió un error: {texto[:300]}"


def _es_transitorio(e):
    """Saturación (503), servidor caído (5xx) o tiempo agotado: vale la pena probar con otro modelo."""
    codigo = getattr(e, "status_code", None) or getattr(e, "code", None)
    return (isinstance(codigo, int) and codigo >= 500) or "Timeout" in type(e).__name__


def _pedir_modelo(texto, cliente, modelos):
    """Pide el modelo al primer modelo de Gemini que responda; los errores transitorios pasan al siguiente."""
    for i, modelo in enumerate(modelos):
        try:
            respuesta = cliente.interactions.create(
                model=modelo,
                input=INSTRUCCIONES + texto,
                response_format={"type": "text", "mime_type": "application/json", "schema": Modelo.model_json_schema()},
                timeout=TIEMPO_LIMITE,
            )
            break
        except Exception as e:      # el SDK de Gemini tiene su propia jerarquía de errores (módulo privado)
            if _es_transitorio(e) and i < len(modelos) - 1:
                continue
            raise ErrorFormulacion(_mensaje_de_error(e)) from e
    salida = getattr(respuesta, "output_text", None)
    if not salida:
        raise ErrorFormulacion("Gemini no devolvió ninguna respuesta. Intente de nuevo.")
    try:
        return Modelo.model_validate_json(salida)
    except ErrorEsquema as e:
        raise ErrorFormulacion("La respuesta de Gemini no tiene el formato esperado. Intente de nuevo "
                               "o escriba el enunciado con más detalle.") from e


# ---------------------------------------------------------------- de la respuesta a la tabla

def a_formulacion(m: Modelo) -> Formulacion:
    """Convierte la respuesta de la IA al formato de la tabla y la valida con el motor propio."""
    if not m.es_problema_pl:
        raise ErrorFormulacion("El texto no parece un problema de programación lineal"
                               + (f": {m.motivo}" if m.motivo else "."))
    if not m.variables or not m.restricciones:
        raise ErrorFormulacion("La IA no encontró variables o restricciones en el enunciado. "
                               "Escríbalo con más detalle (qué se decide, qué se gana o gasta y qué limita).")
    sentido = m.sentido
    c = [v.strip() for v in m.objetivo]
    A = [[v.strip() for v in r.coeficientes] for r in m.restricciones]
    signos = [SIGN_LABEL[r.signo] for r in m.restricciones]
    b = [r.lado_derecho.strip() for r in m.restricciones]
    nombre = m.titulo.strip()[:60]
    try:
        parse_problem(sentido, c, A, signos, b, nombre)      # misma validación que lo escrito a mano
    except ValidationError as e:
        raise ErrorFormulacion("El modelo que propuso la IA tiene datos inválidos:\n"
                               + "\n".join(f"- {msg}" for msg in e.messages)) from e
    return Formulacion(
        problema_raw=(sentido, c, A, signos, b, nombre),
        titulo=nombre,
        variables=[(f"x{j + 1}", v.significado) for j, v in enumerate(m.variables)],
        restricciones=[r.significado for r in m.restricciones],
        supuestos=list(m.supuestos),
    )


def formular(texto, clave=None, modelo=None, cliente=None) -> Formulacion:
    """Formula el enunciado con Gemini. `cliente` permite inyectar uno falso en las pruebas."""
    texto = (texto or "").strip()
    if not texto:
        raise ErrorFormulacion("Escriba el enunciado del problema.")
    if len(texto) > MAX_CARACTERES:
        raise ErrorFormulacion(f"El enunciado es muy largo (máximo {MAX_CARACTERES} caracteres).")
    if cliente is None:
        if not clave:
            raise ErrorFormulacion("No hay una clave de Gemini configurada (GEMINI_API_KEY).")
        try:
            cliente = _cliente_gemini(clave)
        except ImportError as e:
            raise ErrorFormulacion("Falta el paquete google-genai: pip install -r requirements.txt") from e
    modelos = [modelo or MODELO_POR_DEFECTO] + ([MODELO_RESPALDO] if (modelo or MODELO_POR_DEFECTO) != MODELO_RESPALDO else [])
    return a_formulacion(_pedir_modelo(texto, cliente, modelos))
