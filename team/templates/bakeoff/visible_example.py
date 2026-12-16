import unittest
from expr import evaluate, ExprError


class Visible(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(evaluate("1 + 2 * 3"), 7)
        self.assertEqual(evaluate("(1 + 2) * 3"), 9)
        self.assertEqual(evaluate("2 ** 3 ** 2"), 512)
        self.assertEqual(evaluate("-2 ** 2"), -4)
        self.assertEqual(evaluate("7 // 2"), 3)
        self.assertEqual(evaluate("-7 % 3"), 2)
        self.assertEqual(evaluate("x * 2 + y", {"x": 3, "y": 1}), 7)
        self.assertEqual(evaluate("max(1, 2, 3) - min(4, 5)"), -1)

    def test_errors(self):
        for bad in ["", "1 +", "(1", "1 / 0", "foo", "1 2"]:
            with self.assertRaises(ExprError):
                evaluate(bad)


if __name__ == "__main__":
    unittest.main()
