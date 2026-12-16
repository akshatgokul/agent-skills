import ast, math, os, random, sys, time, unittest, operator

sys.path.insert(0, os.environ["EXPR_DIR"])
from expr import evaluate, ExprError  # noqa

LIM = 10 ** 50


class Bad(Exception):
    pass


def chk(v):
    if isinstance(v, complex):
        raise Bad
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        raise Bad
    if abs(v) > LIM:
        raise Bad
    return v


def oracle(text, env):
    """Reference semantics via python's ast. Raises Bad when ExprError expected."""
    tree = ast.parse(text.strip(), mode="eval").body

    def ev(n):
        if isinstance(n, ast.Constant):
            return chk(n.value)
        if isinstance(n, ast.Name):
            return chk(env[n.id])
        if isinstance(n, ast.UnaryOp):
            v = ev(n.operand)
            return chk(-v if isinstance(n.op, ast.USub) else +v)
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            op = type(n.op)
            try:
                if op is ast.Add: return chk(a + b)
                if op is ast.Sub: return chk(a - b)
                if op is ast.Mult: return chk(a * b)
                if op is ast.Div: return chk(a / b)
                if op is ast.FloorDiv: return chk(a // b)
                if op is ast.Mod: return chk(a % b)
                if op is ast.Pow:
                    if isinstance(a, int) and isinstance(b, int) and b > 0 and abs(a) > 1:
                        if b * math.log10(abs(a)) > 51:
                            raise Bad
                    return chk(a ** b)
            except (ZeroDivisionError, OverflowError):
                raise Bad
        if isinstance(n, ast.Call):
            args = [ev(x) for x in n.args]
            f = n.func.id
            if f != "abs" and len(args) == 1:
                return chk(args[0])
            return chk({"min": min, "max": max, "abs": abs}[f](*args))
        raise Bad
    return ev(tree)


class Explicit(unittest.TestCase):
    def eq(self, text, want, env=None):
        got = evaluate(text, env)
        self.assertEqual(got, want, text)
        self.assertIs(type(got), type(want), text)

    def err(self, text, env=None):
        with self.assertRaises(ExprError, msg=repr(text)):
            evaluate(text, env)

    def test_values(self):
        self.eq("1+2*3", 7)
        self.eq("2**3**2", 512)
        self.eq("-2**2", -4)
        self.eq("2**-1", 0.5)
        self.eq("--2", 2)
        self.eq("1 - -2", 3)
        self.eq("+ +3", 3)
        self.eq("4/2", 2.0)
        self.eq("7//2", 3)
        self.eq("-7//2", -4)
        self.eq("7 % -3", -2)
        self.eq("-7.5 // 2", -4.0)
        self.eq("7.5 % 2", 1.5)
        self.eq(".5 + 5.", 5.5)
        self.eq("1e3", 1000.0)
        self.eq("1.5e-2", 0.015)
        self.eq("1.e1", 10.0)
        self.eq("007", 7)
        self.eq("2 ** 0.5 * 2 ** 0.5 > 0 or 1" if False else "2**10", 1024)
        self.eq("10**50", 10 ** 50)
        self.eq("min(3, 1, 2)", 1)
        self.eq("max(1.5, 2)", 2)
        self.eq("abs(-3)", 3)
        self.eq("abs(min(-5, 2)) * 2", 10)
        self.eq("max(1)", 1)
        self.eq("max((1), (2 + 3), 4)", 5)
        self.eq("x ** 2 + y", 11, {"x": 3, "y": 2})
        self.eq("a_1 + _b", 3.5, {"a_1": 1, "_b": 2.5})
        self.eq("  \t1 +\n 2 ", 3)
        self.eq("-x ** 2", -9, {"x": 3})
        self.eq("2 ** -x", 0.125, {"x": 3})
        self.eq("-(-(3))", 3)
        self.eq("-3 ** -2", -(3 ** -2))
        self.eq("8 % 3 ** 2", 8)
        self.eq("2 * 3 % 4", 2)
        self.eq("100 / 10 / 5", 2.0)
        self.eq("1 - 2 - 3", -4)
        self.eq("2 ** 3 * 2", 16)

    def test_errors(self):
        for bad in ["", "   ", "1 +", "+", "(1", "1)", "()", "(1))", "1 2", "2x", "x2 3",
                    "1 * * 2", "1 ** ** 2", "*1", "1 //", "1 + * 2", "1 / 0", "1 // 0", "1 % 0",
                    "1.0 / 0.0", "5 % 0.0", "0 ** -1", "0.0 ** -1", "(-8) ** 0.5", "(-8) ** (1/3)",
                    ".", "1e", "1e+", "1..2", "1.2.3", "1_000", "0x10", "inf", "nan", "1e999", "1e400 * 0",
                    "foo", "foo(1)", "min()", "min(1,)", "min(,1)", "abs()", "abs(1, 2)", "abs(1,)",
                    "min", "max 1", "1 $ 2", "1 ; 2", "1, 2", "(1, 2)", "1 if 2 else 3", "'a'", "1 < 2",
                    "x", "2 ** x ** 2 ** y(1)", "abs", "max(1 2)", "min(1, 2", "min 1, 2)", "1e5e5",
                    "9 ** 9 ** 9", "10 ** 10 ** 10", "10 ** 51", "10 ** 50 * 10", "9 ** 200", "1e51", "1e30 * 1e30",
                    "2 ** 10000", "-10 ** 51", "(10 ** 25) * (10 ** 25) * 10"]:
            self.err(bad)
        self.err("x", {"y": 1})
        self.err("x", {"x": True})
        self.err("x + 1", {"x": "3"})
        self.err("x + 1", {"x": None})
        self.err("x(1)", {"x": 1})

    def test_never_other_exception(self):
        random.seed(7)
        chars = "0123456789.+-*/%()eE xy,minabs_"
        for _ in range(4000):
            s = "".join(random.choice(chars) for _ in range(random.randint(0, 14)))
            try:
                evaluate(s, {"x": 2, "y": 0.5})
            except ExprError:
                pass

    def test_fast_failures(self):
        t = time.time()
        for s in ["9 ** 9 ** 9", "10 ** 10 ** 10", "2 ** 99999999999", "(10**40) ** (10**40)", "7 ** 1e10"]:
            self.err(s)
        self.assertLess(time.time() - t, 2.0)

    def test_long_chain(self):
        t = time.time()
        self.assertEqual(evaluate("+".join(["1"] * 100000)), 100000)
        self.assertEqual(evaluate("1" + " - 1" * 50000), 1 - 50000)
        self.assertLess(time.time() - t, 5.0)

    def test_deep_nesting(self):
        for n in (500, 5000, 20000):
            s = "(" * n + "1" + ")" * n
            try:
                self.assertEqual(evaluate(s), 1)
            except ExprError:
                pass
            s = "-" * n + "1"
            try:
                self.assertEqual(evaluate(s), 1 if n % 2 == 0 else -1)
            except ExprError:
                pass
            s = "(" * n + "1"
            self.err(s)
            s = "2" + "**2" * 0 + "".join(["**(" ] * 0)

    def test_no_forbidden(self):
        import re
        with open(os.path.join(os.environ["EXPR_DIR"], "expr.py")) as fh:
            src = fh.read()
        code = re.sub(r"#.*|'''[\s\S]*?'''|\"\"\"[\s\S]*?\"\"\"", "", src)
        for pat in [r"(?<![.\w])eval\s*\(", r"(?<![.\w])exec\s*\(", r"(?<![.\w])compile\s*\(", r"\bimport\s+ast\b", r"from\s+ast\b", r"__import__"]:
            self.assertIsNone(re.search(pat, code), pat)


class Fuzz(unittest.TestCase):
    def gen(self, rnd, depth=0):
        r = rnd.random()
        if depth > 4 or r < 0.25:
            c = rnd.random()
            if c < 0.45:
                return str(rnd.randint(0, 20))
            if c < 0.65:
                return "%d.%d" % (rnd.randint(0, 9), rnd.randint(0, 99))
            if c < 0.75:
                return rnd.choice(["x", "y", "z"])
            if c < 0.82:
                return rnd.choice([".5", "5.", "1e2", "2.5e-1", "3E1"])
            return str(rnd.randint(0, 5))
        if r < 0.45:
            op = rnd.choice(["+", "-", "*", "/", "//", "%", "**", "**", "+", "-", "*"])
            sp = rnd.choice(["", " "])
            return self.gen(rnd, depth + 1) + sp + op + sp + self.gen(rnd, depth + 1)
        if r < 0.6:
            return rnd.choice(["-", "+", "--", "-"]) + self.gen(rnd, depth + 1)
        if r < 0.78:
            return "(" + self.gen(rnd, depth + 1) + ")"
        f = rnd.choice(["min", "max", "abs"])
        n = 1 if f == "abs" else rnd.randint(1, 3)
        return f + "(" + ", ".join(self.gen(rnd, depth + 1) for _ in range(n)) + ")"

    def test_fuzz(self):
        rnd = random.Random(12345)
        env = {"x": 3, "y": -2.5, "z": 7}
        ok = bad = 0
        fails = []
        for i in range(6000):
            s = self.gen(rnd)
            try:
                want = oracle(s, env)
                exp_err = False
            except (Bad, SyntaxError, KeyError):
                exp_err = True
            except Exception:
                exp_err = True
            try:
                got = evaluate(s, env)
                got_err = False
            except ExprError:
                got_err = True
            if exp_err != got_err:
                fails.append((s, "oracle_err" if exp_err else want, "got_err" if got_err else got))
            elif not exp_err:
                same = (got == want or (isinstance(got, float) and isinstance(want, float)
                                        and math.isclose(got, want, rel_tol=1e-9)))
                if not same or isinstance(got, bool) or type(got) is not type(want):
                    fails.append((s, want, got))
                else:
                    ok += 1
            else:
                bad += 1
        print("\nFUZZ ok=%d err_agree=%d fails=%d" % (ok, bad, len(fails)))
        for f in fails[:8]:
            print("  ", f)
        self.assertEqual(fails, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
