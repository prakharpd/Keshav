"""Exact arithmetic. Small models get sums wrong, code does not."""

import ast
import math
import operator
import re

from backend.tools.base import Result

SIGNS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
         ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
         ast.USub: operator.neg, ast.UAdd: operator.pos}
NAMES = {"sqrt": math.sqrt, "log": math.log10, "ln": math.log, "sin": math.sin, "cos": math.cos,
         "tan": math.tan, "pi": math.pi, "e": math.e, "round": round, "abs": abs}
BIGGEST_POWER = 1000


def value(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name) and node.id in NAMES:
        return NAMES[node.id]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in NAMES:
        return NAMES[node.func.id](*[value(a) for a in node.args])
    if isinstance(node, ast.UnaryOp) and type(node.op) in SIGNS:
        return SIGNS[type(node.op)](value(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in SIGNS:
        left, right = value(node.left), value(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > BIGGEST_POWER:
            raise ValueError("that power is too big")
        return SIGNS[type(node.op)](left, right)
    raise ValueError("not a sum I can do")


def as_expression(text):
    text = (text or "").lower().strip().rstrip("=?. ")
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)  # 1,000 -> 1000
    text = re.sub(r"([\d.]+)\s*%\s*of\s*", r"(\1/100)*", text)
    text = re.sub(r"(?<=\d)\s*[x×]\s*(?=\d)", "*", text)
    return text.replace("÷", "/").replace("^", "**")


def calculate(args, turn):
    expression = as_expression(args["input"])
    try:
        number = value(ast.parse(expression, mode="eval").body)
    except Exception as problem:
        return Result(f"Could not calculate {expression}: {problem}", ok=False)
    if isinstance(number, float):
        number = int(number) if number.is_integer() else round(number, 8)
    return Result(f"{expression} = {number}", reply=f"`{expression}` = **{number}**")
