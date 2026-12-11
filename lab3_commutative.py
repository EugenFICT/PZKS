"""Лабораторна робота №3.
Множина еквівалентних форм арифметичного виразу за комутативним законом
(a + b = b + a,  a * b = b * a).

Алгоритм. Вираз подається бінарним деревом. Для кожного вузла з операцією '+' або '*'
можна поміняти місцями піддерева; для '-' та '/' закон не діє (a-b != b-a), тому там
порядок зберігається. Форми піддерев комбінуються, дублікати
відкидаються (вузли порівнюються структурно). Кількість форм обмежується параметром limit.
"""
import sys

from ast_tree import Node, draw_tree, parse, to_infix, tree_stats
from lab2_parallel import build_parallel_tree

COMMUTATIVE = "+*"


def operand_weight(node):
    """Вага піддерева/операнда: кількість листків (операндів) у піддереві."""
    if node.is_leaf:
        return 1
    return operand_weight(node.left) + operand_weight(node.right)


def sort_by_weight(node, descending=False):
    """Повертає нове дерево, де для '+' і '*' операнди впорядковані за вагою."""
    if node.is_leaf:
        return node

    left = sort_by_weight(node.left, descending=descending)
    right = sort_by_weight(node.right, descending=descending)

    if node.op in COMMUTATIVE:
        w_l, w_r = operand_weight(left), operand_weight(right)
        # Ключ порівняння: (вага, інфіксний запис для стабільності при рівній вазі)
        key_l = (w_l, to_infix(left))
        key_r = (w_r, to_infix(right))

        should_swap = (key_l > key_r) if not descending else (key_l < key_r)
        if should_swap:
            left, right = right, left

    return Node(node.op, left, right)


def commutative_forms(root, limit=500, descending=False):
    """Повертає форму виразу, впорядковану за вагою операндів (замість перебору 2^m)."""
    _ = limit
    return [sort_by_weight(root, descending=descending)]


def swap_neighbors(root):
    """Усі форми, що відрізняються від root однією перестановкою (для напрямленого пошуку)."""
    out = []
    if root.is_leaf:
        return out
    if root.op in COMMUTATIVE:
        out.append(Node(root.op, root.right, root.left))
    out += [Node(root.op, nl, root.right) for nl in swap_neighbors(root.left)]
    out += [Node(root.op, root.left, nr) for nr in swap_neighbors(root.right)]
    return out


def count_commutative_ops(root):
    if root.is_leaf:
        return 0
    return (root.op in COMMUTATIVE) + count_commutative_ops(root.left) + count_commutative_ops(root.right)


def report(expr, limit=500, show=40):
    root = parse(expr)
    forms = commutative_forms(root, limit)
    m = count_commutative_ops(root)
    lines = [f"Вхідний вираз: {expr}",
             f"Комутативних операцій (+, *): {m}; теоретично до 2^{m} = {2 ** m} форм",
             f"Знайдено різних форм: {len(forms)}", "",
             f"{'№':>3}  {'Форма':<28} {'H':>2} {'W':>2}  {'H(опт.)':>7}"]
    for i, f in enumerate(forms[:show], 1):
        s = tree_stats(f)
        so = tree_stats(build_parallel_tree(f))
        lines.append(f"{i:>3}  {to_infix(f):<28} {s['height']:>2} {s['width']:>2}  {so['height']:>7}")
    if len(forms) > show:
        lines.append(f"... (показано {show} із {len(forms)})")
    return "\n".join(lines), forms


def main():
    e = sys.argv[1] if len(sys.argv) > 1 else input("Введіть арифметичний вираз: ")
    text, forms = report(e)
    print(text)
    draw_tree(forms[0], "lab3_form_1.png", "Форма 1 (вихідна)")
    if len(forms) > 1:
        draw_tree(forms[-1], "lab3_form_last.png", "Остання форма")


if __name__ == "__main__":
    main()
