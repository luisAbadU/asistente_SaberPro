"""Cálculo seguro para preguntas de Razonamiento Cuantitativo.

El LLM no hace aritmética de forma confiable, así que propone FÓRMULAS con variables
y este módulo las evalúa. Solo se permiten números, variables, + - * / ** %, paréntesis
y algunas funciones (abs, min, max, round, sum, sqrt, ceil, floor). No se usa eval().
"""
from __future__ import annotations

import ast
import math
import operator
import re

_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}
_FUNCS = {"abs": abs, "min": min, "max": max, "round": round, "sqrt": math.sqrt,
          "ceil": math.ceil, "floor": math.floor,
          "sum": lambda *a: sum(a[0]) if len(a) == 1 and isinstance(a[0], (list, tuple)) else sum(a)}


class ErrorCalculo(ValueError):
    pass


def evaluar(expresion: str, variables: dict[str, float]) -> float:
    try:
        arbol = ast.parse(expresion.replace("^", "**").replace("×", "*").replace("÷", "/"), mode="eval")
    except SyntaxError as e:
        raise ErrorCalculo(f"Fórmula inválida: {expresion}") from e

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.Name):
            if n.id not in variables:
                raise ErrorCalculo(f"La fórmula usa '{n.id}', que no está en 'variables': decláralo con su valor "
                                   f"tal como aparece en el contexto, o no lo uses.")
            return float(variables[n.id])
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, (ast.Div, ast.Mod)) and b == 0:
                raise ErrorCalculo("División por cero")
            if isinstance(n.op, ast.Pow) and abs(b) > 10:
                raise ErrorCalculo("Exponente demasiado grande")
            return _OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and not n.keywords:
            return float(_FUNCS[n.func.id](*[ev(a) for a in n.args]))
        if isinstance(n, (ast.List, ast.Tuple)):
            return [ev(e) for e in n.elts]
        raise ErrorCalculo(f"Operación no permitida en: {expresion}")

    valor = ev(arbol)
    if not isinstance(valor, float) or math.isnan(valor) or math.isinf(valor):
        raise ErrorCalculo(f"Resultado no numérico en: {expresion}")
    return valor


def formatear(valor: float, unidad: str = "", decimales: int = 2) -> str:
    """Formato colombiano: miles con punto y decimales con coma. Ej.: $1.650.000 | 6,67 %"""
    decimales = max(0, min(int(decimales), 4))
    texto = f"{round(valor, decimales):,.{decimales}f}"
    texto = texto.replace(",", "§").replace(".", ",").replace("§", ".")
    u = unidad.strip()
    if u in {"$", "COP", "pesos"}:
        return f"${texto}"
    if u == "%":
        return f"{texto} %"
    return f"{texto} {u}".strip()


_NUM = re.compile(r"\d[\d.,]*")


def numeros_en_texto(texto: str) -> set[float]:
    """Extrae los números de un texto aceptando 3.500.000 / 3,500,000 / 45,0 / 45.5."""
    encontrados: set[float] = set()
    for m in _NUM.finditer(texto):
        s = m.group().rstrip(".,")
        candidatos = {s}
        # formato colombiano (miles con punto, decimal con coma) e inglés
        candidatos.add(s.replace(".", "").replace(",", "."))
        candidatos.add(s.replace(",", ""))
        for c in candidatos:
            try:
                encontrados.add(round(float(c), 6))
            except ValueError:
                pass
    return encontrados


# Números escritos en palabras (el modelo a veces escribe "seis meses" o "una unidad")
_PALABRAS = {
    "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8,
    "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciséis": 16,
    "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "treinta": 30, "cuarenta": 40,
    "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100,
    "doscientos": 200, "trescientos": 300, "quinientos": 500, "mil": 1000, "media": 0.5, "medio": 0.5,
    "doble": 2, "triple": 3, "docena": 12, "mitad": 0.5, "tercio": 1 / 3, "cuarto": 0.25,
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "ten": 10, "twelve": 12, "hundred": 100,
}


def numeros_en_palabras(texto: str) -> set[float]:
    return {float(_PALABRAS[w]) for w in re.findall(r"[a-záéíóúñ]+", texto.lower()) if w in _PALABRAS}


def aparece_en_texto(valor: float, texto: str) -> bool:
    nums = numeros_en_texto(texto) | numeros_en_palabras(texto)
    return any(math.isclose(valor, n, rel_tol=1e-6, abs_tol=1e-6) for n in nums)
