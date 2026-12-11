"""Лабораторна робота №5.
Модель векторної обчислювальної системи з операційними пристроями:
1 суматор (+), 1 блок віднімання (-), 1 блок множення (*), 1 блок ділення (/).

Кожен пристрій виконує одну операцію одночасно (не конвеєрний); різні пристрої
працюють паралельно. Час виконання операцій задається таблицею TIMES (у тактах);
значення за замовчуванням слід замінити на ті, що погоджені з викладачем.

Планування — списочне, за критичним шляхом: коли пристрій вільний, він бере з готових
операцій свого типу ту, в якої найдовший залишковий шлях до кореня дерева.

Показники:
  T1   — час послідовного виконання (сума часів усіх операцій);
  Tkp  — довжина критичного шляху (час при необмеженій кількості пристроїв);
  Tp   — час виконання на системі;
  Ka = T1 / Tp — коефіцієнт прискорення;   E = Ka / N — ефективність, N — кількість пристроїв.
"""
import sys
from dataclasses import dataclass, field

from ast_tree import OP_NAMES, linearize, parse, to_infix
from lab2_parallel import build_parallel_tree

DEFAULT_TIMES = {"+": 1, "-": 2, "*": 3, "/": 4}
DEFAULT_UNITS = {"+": 1, "-": 1, "*": 1, "/": 1}


@dataclass
class Config:
    times: dict = field(default_factory=lambda: dict(DEFAULT_TIMES))
    units: dict = field(default_factory=lambda: dict(DEFAULT_UNITS))

    @property
    def n_units(self):
        return sum(self.units.values())


@dataclass
class Result:
    schedule: list      # (op, пристрій, номер, початок, кінець)
    Tp: int
    T1: int
    Tkp: int
    Ka: float
    E: float
    busy: dict          # завантаження кожного пристрою (частка від Tp)


def critical_path(ops, cfg):
    """Залишковий шлях (включно з власним часом) для кожної операції."""
    parent = {}
    for o in ops:
        for a in o.args:
            if a[0] == "t":
                parent[a[1]] = o.id
    prio = {}
    for o in reversed(ops):                     # батьки мають більші id
        prio[o.id] = cfg.times[o.kind] + (prio[parent[o.id]] if o.id in parent else 0)
    return prio


def simulate(root, cfg=None):
    cfg = cfg or Config()
    ops = linearize(root)
    if not ops:
        return Result([], 0, 0, 0, 1.0, 1.0, {})
    prio = critical_path(ops, cfg)
    by_id = {o.id: o for o in ops}
    free_at = {k: [0] * n for k, n in cfg.units.items()}   # коли звільниться кожен пристрій
    end = {}
    schedule = []
    pending = set(by_id)
    now = 0
    while pending:
        ready = [i for i in pending
                 if all(a[0] == "v" or (a[1] in end and end[a[1]] <= now) for a in by_id[i].args)]
        for kind in cfg.units:
            cand = sorted((i for i in ready if by_id[i].kind == kind),
                          key=lambda i: (-prio[i], by_id[i].level, i))
            for unit, t_free in enumerate(free_at[kind]):
                if t_free <= now and cand:
                    i = cand.pop(0)
                    dur = cfg.times[kind]
                    free_at[kind][unit] = now + dur
                    end[i] = now + dur
                    schedule.append((by_id[i], kind, unit, now, now + dur))
                    pending.discard(i)
        now += 1
    Tp = max(end.values())
    T1 = sum(cfg.times[o.kind] for o in ops)
    Tkp = max(prio.values())
    Ka = T1 / Tp
    busy = {}
    for kind, n in cfg.units.items():
        for u in range(n):
            busy[(kind, u)] = sum(e - s for _, k, uu, s, e in schedule if k == kind and uu == u) / Tp
    return Result(schedule, Tp, T1, Tkp, Ka, Ka / cfg.n_units, busy)


def unit_label(kind, unit, cfg):
    return OP_NAMES[kind] + (f"{unit + 1}" if cfg.units[kind] > 1 else "")


def draw_gantt(res, cfg, path, title=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = [(k, u) for k, n in cfg.units.items() for u in range(n)]
    fig, ax = plt.subplots(figsize=(max(7, res.Tp * 0.45 + 2), 0.7 * len(rows) + 1.4))
    colors = {"+": "#9ec9ff", "-": "#ffb3b3", "*": "#b6e3a8", "/": "#ffe08a"}
    for s_op, kind, unit, s, e in res.schedule:
        y = rows.index((kind, unit))
        ax.barh(y, e - s, left=s, color=colors[kind], edgecolor="#333", height=0.6)
        ax.text((s + e) / 2, y, f"t{s_op.id}", ha="center", va="center", fontsize=8)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([unit_label(k, u, cfg) for k, u in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, res.Tp)
    ax.set_xticks(range(0, res.Tp + 1, max(1, res.Tp // 20)))
    ax.set_xlabel("такти")
    ax.grid(axis="x", ls=":", alpha=0.6)
    ax.set_title(title or f"Діаграма завантаження пристроїв, Tp = {res.Tp}", fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def report(expr, cfg=None, image=None):
    cfg = cfg or Config()
    root = parse(expr)
    tree = build_parallel_tree(root)
    res = simulate(tree, cfg)
    name = lambda a: a[1] if a[0] == "v" else f"t{a[1]}"
    lines = [f"Вираз: {expr}", f"Паралельна форма: {to_infix(tree)}",
             "Час операцій (такти): " + ", ".join(f"{k}={v}" for k, v in cfg.times.items()),
             "Пристрої: " + ", ".join(f"{OP_NAMES[k]}×{n}" for k, n in cfg.units.items()), "",
             f"{'Операція':<18}{'Пристрій':<9}{'Початок':>8}{'Кінець':>8}"]
    for o, kind, unit, s, e in sorted(res.schedule, key=lambda x: (x[3], x[0].id)):
        txt = f"t{o.id} = {name(o.args[0])} {o.kind} {name(o.args[1])}"
        lines.append(f"{txt:<18}{unit_label(kind, unit, cfg):<9}{s:>8}{e:>8}")
    lines += ["",
              f"T1 (послідовно)        = {res.T1}",
              f"Tкр (критичний шлях)   = {res.Tkp}",
              f"Tp (на системі)        = {res.Tp}",
              f"Ka = T1/Tp             = {res.Ka:.3f}",
              f"E  = Ka/N (N={cfg.n_units})        = {res.E:.3f}",
              "Завантаження пристроїв: " + ", ".join(
                  f"{unit_label(k, u, cfg)}={v:.0%}" for (k, u), v in res.busy.items())]
    if image:
        draw_gantt(res, cfg, image)
    return "\n".join(lines), tree, res


def main():
    e = sys.argv[1] if len(sys.argv) > 1 else input("Введіть арифметичний вираз: ")
    text, _, _ = report(e, image="lab5_gantt.png")
    print(text)


if __name__ == "__main__":
    main()
