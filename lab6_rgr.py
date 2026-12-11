"""Лабораторна робота №6 (РГР).
Вибір оптимального способу розпаралелювання арифметичного виразу для векторної
системи з ЛР5 (1 суматор, 1 блок віднімання, 1 блок множення, 1 блок ділення).

1. Множина форм = вихідний вираз ∪ форми за комутативним законом (ЛР3)
                 ∪ форми за дистрибутивним законом (ЛР4).
2. Для кожної форми будуються три дерева (ЛР2):
     «як записано» — дерево точно за дужками форми (без переупорядкування);
     «яруси»       — дерево мінімальної висоти (кожна операція = 1);
     «час»         — дерево мінімального часу при необмежених ресурсах (з урахуванням
                      різного часу операцій).
   Кожне дерево виконується на моделі ЛР5; фіксується Tp.
3. Ka = T1(вихідного виразу) / Tp,  E = Ka / N: прискорення відносно послідовного
   виконання вихідного виразу, тому показники різних форм порівнювані.
4. Оптимальною вважається пара «форма + спосіб побудови» з мінімальним Tp
   (за рівності — з меншою кількістю операцій).
5. Напрямлений пошук: спуск за найкращим сусідом (один крок = одне застосування
   дистрибутивного закону або одна перестановка операндів); порівнюється кількість
   перебраних форм з повним перебором.
"""
import sys
from dataclasses import dataclass

from ast_tree import linearize, parse, to_infix, draw_tree, tree_stats
from lab2_parallel import build_parallel_tree
from lab3_commutative import commutative_forms, swap_neighbors
from lab4_distributive import distributive_forms, neighbors as distr_neighbors
from lab5_vector import Config, simulate, draw_gantt

VARIANTS = ("як записано", "яруси", "час")


def _trees(form, cfg):
    return {"як записано": form,
            "яруси": build_parallel_tree(form),
            "час": build_parallel_tree(form, cfg.times)}


@dataclass
class Row:
    form: object
    source: str
    ops: int
    Tp: dict        # варіант -> Tp
    best_variant: str
    best_Tp: int


def evaluate(form, source, cfg):
    Tp, ops = {}, {}
    for v, t in _trees(form, cfg).items():
        Tp[v] = simulate(t, cfg).Tp
        ops[v] = len(linearize(t))
    bv = min(VARIANTS, key=lambda v: (Tp[v], ops[v]))
    return Row(form, source, ops[bv], Tp, bv, Tp[bv])


def collect_forms(root, limit_comm=200, limit_distr=100):
    forms, src = [root], {root: "вихідна"}
    for f in commutative_forms(root, limit_comm):
        if f not in src:
            src[f] = "комутативна"; forms.append(f)
    for f in distributive_forms(root, limit_distr):
        if f not in src:
            src[f] = "дистрибутивна"; forms.append(f)
    return forms, src


def directed_search(root, cfg, max_steps=30):
    """Спуск за найкращим сусідом. Повертає (шлях [(форма, Tp, кількість операцій)], кількість оцінок)."""
    cache = {}

    def score(f):
        if f not in cache:
            r = evaluate(f, "", cfg)
            cache[f] = (r.best_Tp, r.ops)
        return cache[f]

    cur = root
    path = [(cur,) + score(cur)]
    for _ in range(max_steps):
        nbs = set(distr_neighbors(cur)) | set(swap_neighbors(cur))
        if not nbs:
            break
        best = min(nbs, key=score)
        if score(best) >= score(cur):
            break
        cur = best
        path.append((cur,) + score(cur))
    return path, len(cache)


def run(expr, cfg=None, out_prefix=None, show=15):
    cfg = cfg or Config()
    root = parse(expr)
    T1 = sum(cfg.times[o.kind] for o in linearize(root))
    forms, src = collect_forms(root)
    rows = [evaluate(f, src[f], cfg) for f in forms]
    rows_sorted = sorted(rows, key=lambda r: (r.best_Tp, r.ops))
    best = rows_sorted[0]

    lines = [f"Вираз: {expr}",
             "Час операцій: " + ", ".join(f"{k}={v}" for k, v in cfg.times.items()) +
             f";  N = {cfg.n_units} пристрої",
             f"T1 (вихідний вираз, послідовно) = {T1}",
             f"Всього форм: {len(rows)} (комутативних/дистрибутивних/вихідна: "
             f"{sum(r.source == 'комутативна' for r in rows)}/"
             f"{sum(r.source == 'дистрибутивна' for r in rows)}/1)", "",
             f"{'№':>3} {'Форма':<30} {'Тип':<14} {'Tp(зап.)':>8} {'Tp(яр.)':>8} {'Tp(час)':>8} {'Ka':>6} {'E':>6}"]
    for i, r in enumerate(rows_sorted[:show], 1):
        ka = T1 / r.best_Tp
        lines.append(f"{i:>3} {to_infix(r.form):<30} {r.source:<14} {r.Tp['як записано']:>8} "
                     f"{r.Tp['яр' + 'уси']:>8} {r.Tp['час']:>8} {ka:>6.2f} {ka / cfg.n_units:>6.2f}")
    if len(rows_sorted) > show:
        lines.append(f"... (показано {show} найкращих із {len(rows_sorted)})")
    orig = rows[0]
    ka = T1 / best.best_Tp
    lines += ["",
              f"Вихідна форма:   Tp(зап.)={orig.Tp['як записано']}, Tp(яр.)={orig.Tp['яруси']}, Tp(час)={orig.Tp['час']}",
              f"ОПТИМАЛЬНО: {to_infix(best.form)}  (дерево «{best.best_variant}», {best.ops} операцій)",
              f"            Tp = {best.best_Tp},  Ka = {ka:.3f},  E = {ka / cfg.n_units:.3f}",
              f"Виграш у часі відносно вихідного виразу «як записано»: "
              f"{orig.Tp['як записано'] / best.best_Tp:.2f}×"]

    path, evals = directed_search(root, cfg)
    lines += ["", "Напрямлений пошук (спуск за найкращим сусідом):"]
    for i, (f, tp, ops) in enumerate(path):
        lines.append(f"  крок {i}: {to_infix(f):<30} Tp={tp}, операцій={ops}")
    reached = path[-1][1]
    lines.append(f"  Перебрано форм: {evals} (повний перебір: {len(rows)}); "
                 f"знайдено Tp={reached}, глобальний мінімум Tp={best.best_Tp} — "
                 + ("збігається." if reached == best.best_Tp else "локальний мінімум не збігається з глобальним."))

    if out_prefix:
        tree = _trees(best.form, cfg)[best.best_variant]
        draw_tree(tree, f"{out_prefix}_best_tree.png",
                  f"Оптимальне дерево ({best.best_variant}): {to_infix(tree)}")
        draw_gantt(simulate(tree, cfg), cfg, f"{out_prefix}_best_gantt.png",
                   f"Оптимальна форма: {to_infix(best.form)}, Tp = {best.best_Tp}")
        orig_tree = _trees(root, cfg)["як записано"]
        draw_gantt(simulate(orig_tree, cfg), cfg, f"{out_prefix}_orig_gantt.png",
                   f"Вихідний вираз «як записано»: {to_infix(root)}, Tp = {orig.Tp['як записано']}")
    return "\n".join(lines), dict(rows=rows_sorted, best=best, path=path, evals=evals, T1=T1, cfg=cfg)


def main():
    e = sys.argv[1] if len(sys.argv) > 1 else input("Введіть арифметичний вираз: ")
    text, _ = run(e, out_prefix="lab6")
    print(text)


if __name__ == "__main__":
    main()
