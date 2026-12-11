"""Автоматичні тести: python3 test_all.py"""
import random
from fractions import Fraction

from ast_tree import parse, linearize, to_infix
from lab1_syntax import analyze
from lab2_parallel import build_parallel_tree
from lab3_commutative import commutative_forms
from lab4_distributive import distributive_forms
from lab5_vector import Config, simulate
from lab6_rgr import collect_forms


def ev(n, env):
    if n.is_leaf:
        return Fraction(env[n.name]) if n.name in env else Fraction(n.name)
    a, b = ev(n.left, env), ev(n.right, env)
    return {"+": a + b, "-": a - b, "*": a * b, "/": a / b}[n.op]


def same(t1, t2, trials=30):
    names = sorted({o for o in "abcdefghklmnsdfgADFGHSKLMNBC"})
    ok = 0
    for _ in range(trials):
        env = {c: random.randint(2, 40) for c in names}
        try:
            v1 = ev(t1, env)
        except ZeroDivisionError:
            continue
        try:
            v2 = ev(t2, env)
        except ZeroDivisionError:
            continue
        assert v1 == v2, (to_infix(t1), to_infix(t2), env)
        ok += 1
    return ok > 0


EXPRS = ["(A+B)+C/D+G+(K/L+M+N)", "A/S/D/F/G/H", "A-S-D-F-G-H", "a-(b-c)+d/(e/f)",
         "-a+b*(c-d)/e", "a*b+a*c+a*d+a*e-f/g", "(a+b)*(c-d)/(e+f)+g*h-k", "a/(b/(c/d))-(e-(f-g))"]


def test_roundtrip_and_parallel():
    for e in EXPRS:
        t = parse(e)
        assert parse(to_infix(t)) == t, e
        assert same(t, build_parallel_tree(t)), e
        assert same(t, build_parallel_tree(t, {"+": 1, "-": 2, "*": 3, "/": 4})), e


def test_forms():
    for e in EXPRS[3:7]:
        t = parse(e)
        for f in commutative_forms(t, 60) + distributive_forms(t, 60):
            assert same(t, f), (e, to_infix(f))


def test_schedule_valid():
    cfg = Config()
    for e in EXPRS:
        tree = build_parallel_tree(parse(e))
        res = simulate(tree, cfg)
        ops = {o.id: o for o in linearize(tree)}
        end = {s[0].id: s[4] for s in res.schedule}
        assert len(res.schedule) == len(ops)
        for o, kind, unit, s, en in res.schedule:
            assert en - s == cfg.times[kind]
            for a in o.args:
                if a[0] == "t":
                    assert end[a[1]] <= s, "операція стартувала до готовності операндів"
        for k in cfg.units:                                  # пристрій не виконує дві операції разом
            iv = sorted((s, en) for o, kk, u, s, en in res.schedule if kk == k)
            assert all(iv[i][1] <= iv[i + 1][0] for i in range(len(iv) - 1))
        assert res.Tkp <= res.Tp <= res.T1


def test_lab1():
    good = ["a+b", "(a+b)*c", "-a+(-b)", "sin(x)*2.5", "((a))"]
    bad = {"*a": "start", ")a": "start", "a+": "end", "a++b": "middle", "(a": "brackets",
           "a)": "brackets", "()": "brackets", "a(b)": "middle", "1x+2": "lexical", "a$b": "lexical", "": "start"}
    for g in good:
        assert not analyze(g), g
    for b, cat in bad.items():
        errs = analyze(b)
        assert errs and cat in {e.category for e in errs}, (b, errs)


def test_optimal_height():
    # нижня межа: сума 2^(глибина) <= 2^H (нерівність Крафта) для суми з 7 доданків
    assert tree_h("a+b+c+d+e+f+g+h") == 3 and tree_h("a+b+c+d+e") == 3 and tree_h("a-b-c-d") == 2


def tree_h(e):
    from ast_tree import tree_stats
    return tree_stats(build_parallel_tree(parse(e)))["height"]


if __name__ == "__main__":
    random.seed(1)
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK ", name)
