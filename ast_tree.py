"""Спільний модуль для ЛР2–6: бінарне дерево виразу, парсер, друк, ярусна форма, малювання."""
from dataclasses import dataclass
from typing import Optional

from lab1_syntax import analyze, tokenize

PREC = {"+": 1, "-": 1, "*": 2, "/": 2}
OP_NAMES = {"+": "ADD", "-": "SUB", "*": "MUL", "/": "DIV"}


@dataclass(frozen=True)
class Node:
    """Вузол дерева. op=None — листок (змінна/константа). Вузли незмінні, їх можна
    безпечно використовувати в кількох деревах і порівнювати структурно."""
    op: Optional[str]
    left: Optional["Node"] = None
    right: Optional["Node"] = None
    name: str = ""

    @property
    def is_leaf(self):
        return self.op is None


def leaf(name):
    return Node(None, None, None, name)


def binop(op, left, right):
    return Node(op, left, right)


# ---------------------------------------------------------------- парсер
class _Parser:
    def __init__(self, tokens):
        self.t, self.i = tokens, 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def expr(self):
        t = self.peek()
        if t.kind == "ADD":                       # унарний знак: -x  ->  0-x
            self.i += 1
            first = self.term()
            node = binop("-", leaf("0"), first) if t.text == "-" else first
        else:
            node = self.term()
        while (t := self.peek()) and t.kind == "ADD":
            self.i += 1
            node = binop(t.text, node, self.term())
        return node

    def term(self):
        node = self.factor()
        while (t := self.peek()) and t.kind == "MUL":
            self.i += 1
            node = binop(t.text, node, self.factor())
        return node

    def factor(self):
        t = self.peek()
        self.i += 1
        if t.kind in ("NUM", "VAR"):
            return leaf(t.text)
        if t.kind == "LP":
            e = self.expr()
            self.i += 1                           # ')'
            return e
        raise ValueError("неочікувана лексема " + t.text)


def parse(text):
    """Текст -> бінарне дерево (ліва асоціативність). Перед розбором виконується ЛР1."""
    errs = analyze(text)
    if errs:
        raise ValueError("Вираз містить помилки:\n" + "\n".join(str(e) for e in errs))
    tokens, _ = tokenize(text)
    if any(t.kind == "FUNC" for t in tokens):
        raise ValueError("Функції підтримуються лише в ЛР1; у ЛР2–6 використовуються + - * /")
    return _Parser(tokens).expr()


# ---------------------------------------------------------------- друк
def to_infix(n):
    """Інфіксний запис з мінімальною кількістю дужок, що однозначно відновлює структуру."""
    if n.is_leaf:
        return n.name
    l, r = to_infix(n.left), to_infix(n.right)
    p = PREC[n.op]
    if not n.left.is_leaf and PREC[n.left.op] < p:
        l = f"({l})"
    if not n.right.is_leaf and PREC[n.right.op] <= p:
        r = f"({r})"
    return f"{l}{n.op}{r}"


# ---------------------------------------------------------------- ярусна форма
@dataclass
class Op:
    id: int
    kind: str       # + - * /
    args: list      # елементи: ("v", ім'я) або ("t", id операції)
    level: int      # ярус: 1 + max(ярусів аргументів), для змінних 0


def linearize(root):
    """Дерево -> список операцій у порядку обходу «зліва-направо знизу-вгору».
    Кожне входження операції — окрема операція (спільні підвирази не об'єднуються)."""
    ops = []

    def rec(n):
        if n.is_leaf:
            return ("v", n.name), 0
        a, la = rec(n.left)
        b, lb = rec(n.right)
        op = Op(len(ops) + 1, n.op, [a, b], max(la, lb) + 1)
        ops.append(op)
        return ("t", op.id), op.level

    rec(root)
    return ops


def tree_stats(root):
    """Висота (кількість ярусів), ширина (макс. операцій у ярусі), кількість операцій."""
    ops = linearize(root)
    if not ops:
        return {"height": 0, "width": 0, "ops": 0, "per_level": []}
    h = max(o.level for o in ops)
    per = [sum(1 for o in ops if o.level == k) for k in range(1, h + 1)]
    return {"height": h, "width": max(per), "ops": len(ops), "per_level": per}


def op_counts(root):
    c = {"+": 0, "-": 0, "*": 0, "/": 0}
    for o in linearize(root):
        c[o.kind] += 1
    return c


def tier_table(root):
    """Список ярусів: [(№ярусу, [опис операцій])]."""
    ops = linearize(root)
    name = lambda a: a[1] if a[0] == "v" else f"t{a[1]}"
    res = {}
    for o in ops:
        res.setdefault(o.level, []).append(f"t{o.id} = {name(o.args[0])} {o.kind} {name(o.args[1])}")
    return sorted(res.items())


# ---------------------------------------------------------------- малювання
def draw_tree(root, path, title=None):
    """Малює дерево паралельної форми: операція розташована на своєму ярусі,
    змінні — на ярус нижче за операцію-батька."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    if root.is_leaf:
        return
    counter = [0]

    def layout(n):
        if n.is_leaf:
            x = counter[0]
            counter[0] += 1
            return {"x": x, "lvl": 0, "node": n, "kids": []}
        l, r = layout(n.left), layout(n.right)
        return {"x": (l["x"] + r["x"]) / 2, "lvl": max(l["lvl"], r["lvl"]) + 1,
                "node": n, "kids": [l, r]}

    tree = layout(root)
    items, lines = [], []

    def collect(t, parent_y=None):
        if t["kids"]:
            y = t["lvl"]
            items.append(("op", t["x"], y, t["node"].op))
            for k in t["kids"]:
                ky = collect(k, y)
                lines.append((t["x"], y, k["x"], ky))
        else:
            y = parent_y - 1
            items.append(("leaf", t["x"], y, t["node"].name))
        return y

    collect(tree)
    H, W = tree["lvl"], counter[0]
    fig, ax = plt.subplots(figsize=(max(5, W * 0.9 + 1.5), max(3, H * 0.95 + 1.2)))
    for x1, y1, x2, y2 in lines:
        ax.plot([x1, x2], [y1, y2], color="#555", lw=1.2, zorder=1)
    for kind, x, y, label in items:
        if kind == "op":
            ax.scatter([x], [y], s=520, color="#fff3c4", edgecolor="#b8860b", zorder=2)
            ax.text(x, y, label, ha="center", va="center", fontsize=13, fontweight="bold", zorder=3)
        else:
            ax.text(x, y, label, ha="center", va="center", fontsize=11, zorder=3,
                    bbox=dict(boxstyle="round,pad=0.25", fc="#e3f0ff", ec="#4a78b5"))
    for k in range(1, H + 1):
        ax.axhline(k, color="#ccc", lw=0.6, ls="--", zorder=0)
        ax.text(-0.9, k, f"ярус {k}", va="center", ha="right", fontsize=9, color="#666")
    ax.set_xlim(-1.8, max(W - 0.2, 1))
    ax.set_ylim(-0.6, H + 0.7)
    ax.axis("off")
    if title:
        ax.set_title(title, fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
