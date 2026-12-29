"""Small, offline tools. The trusted caller grants capabilities per request."""

import ast
import operator
import re
from collections.abc import Callable
from datetime import datetime
from decimal import Context, Decimal, DecimalException, localcontext
from zoneinfo import ZoneInfo

DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MONTHS = [
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
]
OPS: dict[type[ast.operator], Callable[[Decimal, Decimal], Decimal]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
WORDS = {
    "plus": "+",
    "moins": "-",
    "fois": "*",
    "multiplié par": "*",
    "divisé par": "/",
    "sur": "/",
    "virgule": ".",
}
NUMBERS = [
    "zéro",
    "un",
    "deux",
    "trois",
    "quatre",
    "cinq",
    "six",
    "sept",
    "huit",
    "neuf",
    "dix",
    "onze",
    "douze",
    "treize",
    "quatorze",
    "quinze",
    "seize",
]


def calculate(expression: str) -> str:
    """Parse bounded arithmetic. Decimal literals never pass through binary floats."""
    if len(expression) > 160:
        raise ValueError
    source = expression.lower().translate(str.maketrans("×÷−,", "*/-."))
    for word, symbol in WORDS.items():
        source = re.sub(rf"\b{word}\b", symbol, source)
    for n, word in enumerate(NUMBERS):
        source = re.sub(rf"\b{word}\b", str(n), source)
    source = re.sub(r"(?<=\d)\s*x\s*(?=\d)", "*", source)
    source = re.sub(r"\s*\.\s*", ".", source).strip()
    if not re.fullmatch(r"[0-9.()+*/ -]+", source) or re.search(r"\d{25}", source):
        raise ValueError

    def visit(node: ast.expr) -> Decimal:
        if isinstance(node, ast.Constant) and type(node.value) in (float, int):
            return Decimal(ast.get_source_segment(source, node) or "")
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            value = visit(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](visit(node.left), visit(node.right))
        raise ValueError

    try:
        tree = ast.parse(source, mode="eval")
        if sum(1 for _ in ast.walk(tree)) > 64:
            raise ValueError
        with localcontext(Context(prec=28, Emin=-60, Emax=60)):
            result = visit(tree.body)
            if not result.is_finite() or (result and abs(result.adjusted()) > 50):
                raise ValueError
            return format(result.normalize(), "f").replace(".", ",") if result else "0"
    except (SyntaxError, DecimalException):
        raise ValueError from None


def get_datetime(zone: str | None = None, *, now: datetime | None = None) -> datetime:
    if now is not None and now.utcoffset() is None:
        raise ValueError
    instant = now if now is not None else datetime.now().astimezone()
    return instant.astimezone(ZoneInfo(zone) if zone else None)


def reply(
    message: str,
    *,
    allowed: frozenset[str] = frozenset(),
    zone: str | None = None,
    now: datetime | None = None,
) -> str | None:
    """None means ordinary conversation. Never forward a refused tool call."""
    text = " ".join(message.lower().replace("’", "'").split()).rstrip(" ?!.")
    text = re.sub(r"^jarvis[, ]+", "", text)
    text = re.sub(r"[, ]+s'il (?:te|vous) plaît$", "", text)
    text = re.sub(r"^(?:peux-tu|peux tu|pourrais-tu) me dire ", "", text)
    text = re.sub(r"^donne moi ", "donne-moi ", text)
    text = re.sub(r" aujourd'hui$", "", text)
    date = text in {
        "quelle date",
        "quelle est la date actuelle",
        "donne-moi la date",
        "quel jour on est",
        "c'est quel jour",
        "quelle est la date",
        "quelle est la date du jour",
        "quelle est la date d'aujourd'hui",
        "on est le combien",
        "quel jour sommes-nous",
        "quel jour sommes nous",
        "on est quel jour",
        "date du jour",
        "quelle date sommes-nous",
    }
    clock = text in {
        "quelle heure est-il",
        "quelle heure est-il maintenant",
        "quelle heure il est",
        "quelle est l'heure",
        "quelle est l'heure actuelle",
        "quelle heure est il",
        "il est quelle heure",
        "donne-moi l'heure",
        "quelle heure est-ce",
        "l'heure",
    }
    both = text in {
        "date et heure",
        "la date et l'heure",
        "donne-moi la date et l'heure du jour",
        "donne-moi la date et l'heure",
        "quelle est la date et l'heure",
    }
    if date or clock or both:
        if "get_datetime" not in allowed:
            return "Accès à l’horloge refusé."
        t = get_datetime(zone, now=now)
        day = f"Nous sommes le {DAYS[t.weekday()]} {t.day} {MONTHS[t.month - 1]} {t.year}."
        hour = f"Il est {t.hour} h {t.minute:02d}."
        return f"{day} {hour}" if both else day if date else hour
    match = re.fullmatch(
        r"(?:calcule[r]?|combien (?:font|fait)|ça fait combien|combien vaut)[: ,]+(.+)",
        text,
    )
    if not match and not re.fullmatch(r"[0-9( +\-][0-9()., +*/×÷x\-]*", text):
        return None
    if "calculate" not in allowed:
        return "Calcul non autorisé."
    try:
        return f"Le résultat est {calculate(match[1] if match else text)}."
    except ValueError:
        return "Calcul impossible. Vérifie les nombres et les opérations."
