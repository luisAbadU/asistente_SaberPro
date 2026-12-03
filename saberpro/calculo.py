"""Cálculo seguro para preguntas de Razonamiento Cuantitativo.

El LLM no hace aritmética de forma confiable, así que propone FÓRMULAS con variables
y este módulo las evalúa. Solo se permiten números, variables, + - * / ** %, paréntesis
y algunas funciones (abs, min, max, round, sum, sqrt). No se usa eval().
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
                raise ErrorCalculo(f"Variable no definida: {n.id}")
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


def aparece_en_texto(valor: float, texto: str) -> bool:
    nums = numeros_en_texto(texto)
    return any(math.isclose(valor, n, rel_tol=1e-6, abs_tol=1e-6) for n in nums)
