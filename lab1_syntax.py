"""Лабораторна робота №1.
Лексичний та синтаксичний аналіз арифметичного виразу.

Синтаксичний аналізатор реалізовано як кінцевий автомат (таблиця переходів
TRANSITIONS). Аналізатор не зупиняється на першій помилці: він «відновлюється»
і продовжує розбір, тому результатом є повний список помилок.
"""
import re
import sys
from dataclasses import dataclass

# Імена функцій, що допускаються лексичним аналізатором (за погодженням з викладачем)
FUNCS = {"sin", "cos", "tg", "tan", "ctg", "exp", "ln", "log", "sqrt", "abs"}

NUM_RE = re.compile(r"\d+(\.\d+)?")
ID_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


@dataclass
class Token:
    kind: str   # NUM, VAR, FUNC, ADD, MUL, LP, RP
    text: str
    pos: int    # позиція в рядку (з 1)


@dataclass
class SyntaxError_:
    pos: int
    category: str   # lexical / start / middle / end / brackets
    message: str

    def __str__(self):
        return f"[поз. {self.pos}] {self.message}"


# ----------------------------------------------------------------- лексика
def tokenize(text):
    """Лексичний аналіз: повертає (список лексем, список лексичних помилок)."""
    tokens, errors = [], []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
        elif c in "+-":
            tokens.append(Token("ADD", c, i + 1)); i += 1
        elif c in "*/":
            tokens.append(Token("MUL", c, i + 1)); i += 1
        elif c == "(":
            tokens.append(Token("LP", c, i + 1)); i += 1
        elif c == ")":
            tokens.append(Token("RP", c, i + 1)); i += 1
        elif c.isdigit() or c == ".":
            j = i
            while j < n and (text[j].isalnum() or text[j] in "._"):
                j += 1
            word = text[i:j]
            if not NUM_RE.fullmatch(word):
                errors.append(SyntaxError_(
                    i + 1, "lexical",
                    f"неправильно записана константа або ім'я змінної '{word}'"))
            tokens.append(Token("NUM", word, i + 1))
            i = j
        elif c.isalpha() or c == "_":
            j = i
            while j < n and (text[j].isalnum() or text[j] == "_"):
                j += 1
            word = text[i:j]
            k = j
            while k < n and text[k].isspace():
                k += 1
            if not ID_RE.fullmatch(word):
                errors.append(SyntaxError_(
                    i + 1, "lexical",
                    f"ім'я '{word}' містить недопустимі символи "
                    f"(дозволені лише латинські літери, цифри та '_')"))
                tokens.append(Token("VAR", word, i + 1))
            elif word.lower() in FUNCS and k < n and text[k] == "(":
                tokens.append(Token("FUNC", word, i + 1))
            else:
                tokens.append(Token("VAR", word, i + 1))
            i = j
        else:
            errors.append(SyntaxError_(i + 1, "lexical", f"недопустимий символ '{c}'"))
            i += 1
    return tokens, errors


# ------------------------------------------------- кінцевий автомат (синтаксис)
# Стани автомата
S_START = "START"      # початок виразу
S_OPEN = "OPEN"        # щойно прочитано '('
S_UNARY = "UNARY"      # прочитано унарний знак +/- на початку виразу чи після '('
S_OPERAND = "OPERAND"  # прочитано операнд (константа, змінна) або ')'
S_OP = "OP"            # прочитано бінарну операцію
S_FUNC = "FUNC"        # прочитано ім'я функції (очікується '(')

# Таблиця переходів: (стан, клас лексеми) -> (новий стан, зміна глибини дужок)
# Переходи, яких у таблиці немає, обробляються як помилки у функції _on_error.
TRANSITIONS = {
    # стани, що очікують операнд
    **{(s, k): (S_OPERAND, 0) for s in (S_START, S_OPEN, S_UNARY, S_OP) for k in ("NUM", "VAR")},
    **{(s, "FUNC"): (S_FUNC, 0) for s in (S_START, S_OPEN, S_UNARY, S_OP)},
    **{(s, "LP"): (S_OPEN, +1) for s in (S_START, S_OPEN, S_UNARY, S_OP)},
    (S_START, "ADD"): (S_UNARY, 0),
    (S_OPEN, "ADD"): (S_UNARY, 0),
    # після операнда
    (S_OPERAND, "ADD"): (S_OP, 0),
    (S_OPERAND, "MUL"): (S_OP, 0),
    (S_OPERAND, "RP"): (S_OPERAND, -1),
    (S_FUNC, "LP"): (S_OPEN, +1),
}


def _describe(tok):
    return {"NUM": f"константа '{tok.text}'", "VAR": f"змінна '{tok.text}'",
            "FUNC": f"функція '{tok.text}'", "LP": "дужка '('", "RP": "дужка ')'",
            "ADD": f"операція '{tok.text}'", "MUL": f"операція '{tok.text}'"}[tok.kind]


def _on_error(state, tok, prev, depth, errors):
    """Обробка недопустимого переходу. Повертає (новий стан, зміна глибини)."""
    p = tok.pos
    if state == S_OPERAND:  # після операнда з'явився операнд/функція/'(' без операції
        what = {"NUM": "операндами", "VAR": "операндами", "FUNC": "операндом і функцією",
                "LP": "операндом і відкритою дужкою"}[tok.kind]
        errors.append(SyntaxError_(
            p, "middle",
            f"відсутня операція між {what}: '{prev.text}' та '{tok.text}'"))
        return {"NUM": (S_OPERAND, 0), "VAR": (S_OPERAND, 0),
                "FUNC": (S_FUNC, 0), "LP": (S_OPEN, +1)}[tok.kind]
    if state == S_START:
        if tok.kind == "MUL":
            errors.append(SyntaxError_(p, "start", f"вираз не може починатися з операції '{tok.text}'"))
            return S_START, 0
        if tok.kind == "RP":
            errors.append(SyntaxError_(p, "start", "вираз не може починатися із закритої дужки"))
            return S_START, 0
    if state == S_OPEN:
        if tok.kind == "MUL":
            errors.append(SyntaxError_(p, "middle", f"операція '{tok.text}' після відкритої дужки"))
            return S_OPEN, 0
        if tok.kind == "RP":
            errors.append(SyntaxError_(p, "brackets", "порожні дужки '()'"))
            return S_OPERAND, -1
    if state in (S_OP, S_UNARY):
        if tok.kind in ("ADD", "MUL"):
            errors.append(SyntaxError_(
                p, "middle", f"подвійна операція: '{prev.text}' та '{tok.text}'"))
            return S_OP, 0
        if tok.kind == "RP":
            errors.append(SyntaxError_(
                p, "middle", f"операція '{prev.text}' стоїть перед закритою дужкою"))
            return S_OPERAND, -1
    if state == S_FUNC:
        errors.append(SyntaxError_(p, "middle", f"після імені функції '{prev.text}' очікується '('"))
        return S_FUNC, 0
    raise AssertionError((state, tok))  # недосяжно


def analyze(text):
    """Повний аналіз виразу. Повертає список помилок (порожній — вираз коректний)."""
    tokens, errors = tokenize(text)
    if not tokens and not errors:
        return [SyntaxError_(1, "start", "порожній вираз")]

    state, depth, prev = S_START, 0, None
    open_stack = []   # позиції відкритих дужок
    for tok in tokens:
        key = (state, tok.kind)
        if key in TRANSITIONS:
            new_state, d = TRANSITIONS[key]
            if tok.kind == "RP" and depth == 0:
                errors.append(SyntaxError_(
                    tok.pos, "brackets", "зайва закрита дужка (немає відповідної відкритої)"))
                new_state, d = state, 0
        else:
            new_state, d = _on_error(state, tok, prev, depth, errors)
            if tok.kind == "RP" and d == -1 and depth == 0:
                errors.append(SyntaxError_(
                    tok.pos, "brackets", "зайва закрита дужка (немає відповідної відкритої)"))
                d = 0
        if d == +1:
            open_stack.append(tok.pos)
        elif d == -1 and open_stack:
            open_stack.pop()
        depth += d
        state, prev = new_state, tok

    # перевірка кінця виразу
    if state in (S_OP, S_UNARY):
        errors.append(SyntaxError_(
            prev.pos, "end", f"вираз не може закінчуватися операцією '{prev.text}'"))
    elif state == S_FUNC:
        errors.append(SyntaxError_(prev.pos, "end", f"після функції '{prev.text}' немає аргументу"))
    for pos in open_stack:
        errors.append(SyntaxError_(pos, "brackets", "відкрита дужка не має відповідної закритої"))
    errors.sort(key=lambda e: e.pos)
    return errors


def main():
    exprs = sys.argv[1:] or [input("Введіть арифметичний вираз: ")]
    for e in exprs:
        errs = analyze(e)
        print(f"Вираз: {e}")
        if errs:
            print(f"  Знайдено помилок: {len(errs)}")
            for er in errs:
                print("  -", er)
        else:
            print("  Помилок не виявлено.")


if __name__ == "__main__":
    main()
