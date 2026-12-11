"""Лабораторна робота №2.
Автоматичне розпаралелювання арифметичного виразу: побудова дерева паралельної
форми максимальної ширини та мінімальної висоти.

Алгоритм
1. Ланцюжки однорідних операцій розгортаються в «плоский» список операндів:
     a+b-c+d  ->  додатні {a,b,d}, від'ємні {c}      (група «+ -»)
     a*b/c*d  ->  чисельник {a,b,d}, знаменник {c}   (група «* /»)
   Дужки та вкладені ланцюжки тієї ж групи розкриваються з урахуванням знака:
     a-(b-c) = a-b+c,    a/(b/c) = a*c/b.
2. Кожен операнд (підвираз) будується рекурсивно, і запам'ятовується його ярус.
3. Операнди групи зливаються «жадібно»: щоразу беруться два операнди з найменшим
   ярусом (як у побудові дерева Гаффмана для критерію max+1). Це дає мінімальну
   висоту. Правила злиття для групи «+ -» (аналогічно для «* /»):
     (+,+) -> x + y        (+,-) -> x - y        (-,-) -> x + y, результат «від'ємний»
   Тим самим ланцюжки a-b-c-d та a/b/c/d записуються як a-(b+c+d) та a/(b*c*d),
   і розпаралелюються без втрати еквівалентності (спосіб 1 з методичних вказівок).
"""
import heapq
import sys

from ast_tree import (Node, binop, draw_tree, op_counts, parse, tier_table,
                      to_infix, tree_stats)


def _collect(node, group, inv, out):
    """Розгортає ланцюжок операцій групи у плоский список пар (підвираз, інверсія)."""
    if not node.is_leaf and node.op in group:
        _collect(node.left, group, inv, out)
        _collect(node.right, group, inv ^ (node.op == group[1]), out)
    else:
        out.append((node, inv))


def _build(node, times=None):
    """Повертає (оптимізоване дерево, його «вартість»).
    Без times вартість — це ярус (кожна операція = 1). Якщо задано times (час кожної
    операції), вартість — це момент готовності результату при необмежених ресурсах."""
    cost = (lambda op: 1) if times is None else (lambda op: times[op])
    if node.is_leaf:
        return node, 0
    group = "+-" if node.op in "+-" else "*/"
    items = []
    _collect(node, group, False, items)
    heap, cnt = [], 0
    for sub, inv in items:
        tree, lvl = _build(sub, times)
        heap.append((lvl, cnt, tree, inv))
        cnt += 1
    heapq.heapify(heap)
    while len(heap) > 1:
        la, _, ta, ia = heapq.heappop(heap)
        lb, _, tb, ib = heapq.heappop(heap)
        if not ia and not ib:
            new, inv = binop(group[0], ta, tb), False
        elif ia and ib:
            new, inv = binop(group[0], ta, tb), True
        elif ib:
            new, inv = binop(group[1], ta, tb), False
        else:
            new, inv = binop(group[1], tb, ta), False
        heapq.heappush(heap, (max(la, lb) + cost(new.op), cnt, new, inv))
        cnt += 1
    lvl, _, tree, inv = heap[0]
    assert not inv, "хоча б один операнд групи завжди додатний"
    return tree, lvl


def build_parallel_tree(root, times=None):
    """Бінарне дерево виразу -> дерево паралельної форми мінімальної висоти
    (або мінімального часу при необмежених ресурсах, якщо задано times)."""
    return _build(root, times)[0]


def report(expr, image=None):
    root = parse(expr)
    tree = build_parallel_tree(root)
    st = tree_stats(tree)
    out = [f"Вхідний вираз:        {expr}",
           f"Паралельна форма:     {to_infix(tree)}",
           f"Операцій: {st['ops']} {op_counts(tree)}",
           f"Висота дерева H = {st['height']} ярусів, ширина W = {st['width']}",
           f"Операцій на ярусах:   {st['per_level']}",
           "Ярусно-паралельна форма:"]
    for k, items in tier_table(tree):
        out.append(f"  ярус {k}: " + ";  ".join(items))
    seq = tree_stats(root)
    out.append(f"Послідовно (одиничні часи): {seq['ops']} кроків; "
               f"прискорення K = {st['ops']}/{st['height']} = {st['ops'] / st['height']:.2f}; "
               f"ефективність E = K/W = {st['ops'] / st['height'] / st['width']:.2f}")
    if image:
        draw_tree(tree, image, f"Дерево паралельної форми: {expr}")
    return "\n".join(out), tree


def main():
    exprs = sys.argv[1:] or [input("Введіть арифметичний вираз: ")]
    for i, e in enumerate(exprs, 1):
        text, _ = report(e, image=f"lab2_tree_{i}.png")
        print(text, "\n")


if __name__ == "__main__":
    main()
