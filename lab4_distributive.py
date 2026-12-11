"""Лабораторна робота №4.
Множина еквівалентних форм арифметичного виразу за дистрибутивним законом
a*(b+c) = a*b + a*c   (у обидва боки: розкриття дужок і винесення спільного множника).

Правила перетворення вузла (X, Y, Z — довільні піддерева, ± — '+' або '-'):
  розкриття:   X*(Y±Z) -> X*Y ± X*Z        (Y±Z)*X -> Y*X ± Z*X
  винесення:   X*Y ± X*Z -> X*(Y±Z)        Y*X ± Z*X -> (Y±Z)*X
Дужки після '/' не розкриваються (a/(b+c) != a/b + a/c).
Алгоритм: пошук вшир від вихідного виразу; на кожному кроці правило застосовується
в одному (будь-якому) місці дерева; нові форми додаються до множини, дублікати
відкидаються. Пошук обмежений max_forms.
"""
import sys
from collections import deque

from ast_tree import (Node, draw_tree, op_counts, parse, to_infix, tree_stats)
from lab2_parallel import build_parallel_tree

ADDSUB = "+-"


def _rewrites_here(n):
    res = []
    if n.is_leaf:
        return res
    l, r = n.left, n.right
    if n.op == "*":
        if not r.is_leaf and r.op in ADDSUB:      # X*(Y±Z)
            res.append(Node(r.op, Node("*", l, r.left), Node("*", l, r.right)))
        if not l.is_leaf and l.op in ADDSUB:      # (Y±Z)*X
            res.append(Node(l.op, Node("*", l.left, r), Node("*", l.right, r)))
    elif n.op in ADDSUB:
        if not l.is_leaf and not r.is_leaf and l.op == "*" and r.op == "*":
            if l.left == r.left:                  # X*Y ± X*Z
                res.append(Node("*", l.left, Node(n.op, l.right, r.right)))
            if l.right == r.right:                # Y*X ± Z*X
                res.append(Node("*", Node(n.op, l.left, r.left), l.right))
    return res


def neighbors(root):
    """Усі форми, що отримуються з root одним застосуванням дистрибутивного закону."""
    out = list(_rewrites_here(root))
    if not root.is_leaf:
        out += [Node(root.op, nl, root.right) for nl in neighbors(root.left)]
        out += [Node(root.op, root.left, nr) for nr in neighbors(root.right)]
    return out


def distributive_forms(root, max_forms=300):
    """Замикання за дистрибутивним законом (пошук вшир). Перший елемент — вихідний вираз."""
    seen = {root}
    order = [root]
    queue = deque([root])
    while queue and len(order) < max_forms:
        cur = queue.popleft()
        for nb in neighbors(cur):
            if nb not in seen:
                seen.add(nb)
                order.append(nb)
                queue.append(nb)
                if len(order) >= max_forms:
                    break
    return order


def report(expr, max_forms=300, show=40):
    root = parse(expr)
    forms = distributive_forms(root, max_forms)
    lines = [f"Вхідний вираз: {expr}", f"Знайдено різних форм: {len(forms)}", "",
             f"{'№':>3}  {'Форма':<34} {'Опер.':>5} {'H':>2} {'W':>2}  {'H(опт.)':>7} {'W(опт.)':>7}"]
    for i, f in enumerate(forms[:show], 1):
        s = tree_stats(f)
        so = tree_stats(build_parallel_tree(f))
        lines.append(f"{i:>3}  {to_infix(f):<34} {s['ops']:>5} {s['height']:>2} {s['width']:>2}"
                     f"  {so['height']:>7} {so['width']:>7}")
    if len(forms) > show:
        lines.append(f"... (показано {show} із {len(forms)})")
    return "\n".join(lines), forms


def main():
    e = sys.argv[1] if len(sys.argv) > 1 else input("Введіть арифметичний вираз: ")
    text, forms = report(e)
    print(text)
    best = min(forms, key=lambda f: tree_stats(build_parallel_tree(f))["height"])
    draw_tree(build_parallel_tree(best), "lab4_best.png", "Форма з мінімальною висотою: " + to_infix(best))


if __name__ == "__main__":
    main()
