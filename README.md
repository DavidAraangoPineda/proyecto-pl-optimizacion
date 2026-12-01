# Aplicación de Programación Lineal

Proyecto de Optimización — Universidad de Antioquia, Facultad de Ingeniería, Departamento de Ingeniería de Sistemas.

**Integrantes:** David Arango Pineda · Juan Ignacio Parra

**Aplicación en línea:** https://simplex-gran-m-udea.streamlit.app · **Manual:** [PDF](docs/Manual_Usuario.pdf) · [Markdown](docs/MANUAL_USUARIO.md)

Aplicación web (Streamlit) que resuelve problemas de programación lineal con **método propio** —**Gran M** sobre tablero y **simplex revisado**— y muestra el proceso completo, no solo la respuesta. Toda la aritmética es **exacta con fracciones** (sin errores de redondeo).

> Las librerías de optimización (scipy) se usan **únicamente en las pruebas** para verificar los resultados del método propio; nunca para producirlos.

## Funcionalidades

| Requisito del enunciado | Dónde |
|---|---|
| Entrada general: Max/Min, n variables, m restricciones (≤, ≥, =), LD de cualquier signo, validación con mensajes claros | `lp/model.py`, `app.py` |
| Método propio (Gran M y simplex revisado) | `lp/bigm.py`, `lp/revised.py`, `lp/standard.py` |
| Modo directo o paso a paso (forma estándar, entrante, razón mínima, saliente, pivote, tablero / B⁻¹, básicas y costos reducidos) | `lp/render.py`, pestaña «Paso a paso» |
| Solución óptima: variables, Z, holgura/exceso por restricción | `lp/analysis.py`, pestaña «Resultado» |
| Método gráfico (2 variables): región sombreada, restricciones rotuladas, vértices con Z, recta de Z; región vacía (semiplanos de cada restricción) y no acotada (flecha hacia donde Z crece); avisa si n > 2 | `lp/geometry.py`, `lp/graphical.py` |
| Sensibilidad: precios sombra, costos reducidos, rango de coeficientes y de lados derechos, con interpretación | `lp/analysis.py` |
| Casos especiales: infactible, no acotado, óptimos múltiples, degenerado (mensajes claros) | `lp/analysis.py` |
| Interfaz gráfica: agregar/quitar variables y restricciones, editar y re-resolver sin reiniciar | `app.py` |
| **Bonos:** dos métodos comparados · fracciones exactas · exportar a PDF · cargar/guardar JSON | pestañas «Comparar métodos» y «Exportar», barra lateral |
| **Extra:** explicación animada y narrada «El viaje del Simplex» del problema resuelto, dentro de la app y descargable como HTML | `lp/presentation.py`, `presentacion/`, pestañas «Animación» y «Exportar» |
| **Extra:** explicación de cada pestaña (desplegables ℹ️) y modo oscuro | `interfaz/ayuda.py`, `app.py` |
| **Extra:** formular desde el **enunciado en palabras** — una IA (Google Gemini, plan gratis) llena la tabla; el usuario revisa y el motor propio resuelve | `ia/formular.py`, sección «✍️ Escribir el enunciado en palabras» |

## Requisitos

- Python 3.11 o superior (probado con 3.14, la versión del despliegue)
- Dependencias de `requirements.txt` (streamlit, matplotlib, pandas, reportlab)

## Instalación

```bash
git clone https://github.com/DavidAraangoPineda/proyecto-pl-optimizacion.git
cd proyecto-pl-optimizacion
python -m venv .venv
# Windows:  .venv\Scripts\activate        Linux/Mac:  source .venv/bin/activate
pip install -r requirements.txt
```

## Ejecución

**En línea (sin instalar nada):** https://simplex-gran-m-udea.streamlit.app

En el equipo propio:

```bash
streamlit run app.py
```

Se abre en `http://localhost:8501`. Desde la barra lateral se elige el método, el modo (directa / paso a paso), el formato de números (fracciones / decimales) y se pueden cargar los 7 ejemplos del enunciado o un archivo JSON (hay ejemplos en [`examples/`](examples)).

### Formular desde un enunciado en palabras (opcional)

La función «✍️ Escribir el enunciado en palabras» usa **Google Gemini** (plan gratis de Google AI Studio) solo
para **formular**: propone el modelo y lo carga en la tabla. **Resolver sigue siendo el motor propio.** Sin
clave, la aplicación funciona igual y solo esa función queda deshabilitada.

1. Cree una clave gratis en https://aistudio.google.com/apikey.
2. **Local:** copie `.streamlit/secrets.toml.example` como `.streamlit/secrets.toml` y pegue la clave
   (ese archivo está en `.gitignore`: **nunca suba la clave al repositorio**).
3. **Streamlit Cloud:** *Manage app → Settings → Secrets* → `GEMINI_API_KEY = "su-clave"`.

En el plan gratis Google puede usar los textos enviados para mejorar sus productos; no pegue información sensible.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest tests -q
```

Las pruebas (61) cubren los 7 problemas del enunciado con ambos métodos, 400 problemas aleatorios contra scipy (óptimo, infactible, no acotado), la sensibilidad (re-resolviendo con los parámetros perturbados), la validación de la entrada, el método gráfico, la animación, la interfaz completa (resuelve cada ejemplo con ambos métodos), la formulación desde un enunciado (con un cliente de Gemini falso, sin internet) y las reglas de arquitectura.

Para regenerar el PDF del manual: `python docs/generar_manual_pdf.py` (usa Microsoft Edge o Chrome).

## Estructura

```
app.py                  Interfaz (Streamlit)
interfaz/ayuda.py       Explicación de cada parte de la aplicación (desplegables ℹ️)
ia/formular.py          Formulación con IA (Gemini) desde un enunciado en palabras; nunca resuelve
lp/numbers.py           Fracciones, números a + b·M (Gran M simbólica) y expresiones lineales
lp/linalg.py            Álgebra lineal exacta (identidad, inversa, producto)
lp/model.py             Problema, validación, JSON, ejemplos
lp/standard.py          Forma estándar (holguras, excesos, artificiales)
lp/common.py            Reglas de pivoteo compartidas por los dos métodos
lp/bigm.py              Método de la Gran M (tablero)
lp/revised.py           Simplex revisado (B⁻¹ explícita)
lp/analysis.py          Interpretación, casos especiales y sensibilidad
lp/geometry.py          Vértices y región factible en 2D (sin dibujo)
lp/solver.py            Punto de entrada: resolver con el método elegido
lp/render.py            Tablas y justificaciones del paso a paso
lp/graphical.py         Método gráfico (matplotlib)
lp/pdf_export.py        Exportación a PDF
lp/presentation.py      Datos y HTML de la presentación animada
presentacion/           Presentación (HTML/CSS/JS); `python -m lp.presentation` regenera js/datos.js
tests/                  Pruebas (scipy solo para verificar)
docs/                   Manual, guía de sustentación, arquitectura y propuesta del Sprint 1
examples/               Problemas de ejemplo en JSON
```

La separación por capas y sus reglas (verificadas por las pruebas) están en [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md).

## Decisiones de diseño

- **M simbólica:** los costos se guardan como `a + b·M` y se comparan lexicográficamente, sin fijar un valor numérico para M.
- **Regla de pivoteo:** entra el mayor `cj − zj` positivo (empates: menor índice); sale la menor razón (empates: menor índice, que además señala degeneración). Tras 200 iteraciones se pasa a la regla de Bland para evitar ciclos. Ambos métodos usan la misma regla, por lo que sus iteraciones son comparables.
- **Infactibilidad:** si la Gran M termina «no acotada» con artificiales positivas, se verifica la factibilidad (fase 1) antes de declarar no acotado.

## Cronograma

| Sprint | Fecha | Entrega |
|--------|-------|---------|
| Sprint 1 | 18 nov 2026 | Propuesta: [informe PDF](docs/Sprint1_Propuesta.pdf) · [resumen](docs/SPRINT1_PROPUESTA.md) |
| Sprint 2 | 27 nov 2026 | Avance |
| Sprint 3 | 4 dic 2026 | Entrega final y sustentación |

## Entregables

- [x] Repositorio con código fuente
- [x] README con requisitos, instalación y ejecución
- [x] Aplicación web en línea: https://simplex-gran-m-udea.streamlit.app
- [x] Manual de usuario (4 páginas, capturas de 2 problemas resueltos) — [PDF](docs/Manual_Usuario.pdf) · [Markdown](docs/MANUAL_USUARIO.md)
- [x] Guía de sustentación y guion del video — [docs/SUSTENTACION.md](docs/SUSTENTACION.md)
- [ ] Video de demostración (máx. 5 min)
- [ ] Historial de commits de ambos integrantes
