import unittest

import libsbml as ls

from sbmlpbkutils.reporting.mathml import astnode_to_latex


class AstNodeToLatexTests(unittest.TestCase):

    def assert_formula(self, formula, expected, mathrm_variables=True):
        ast = ls.parseL3Formula(formula)
        self.assertIsNotNone(ast)
        self.assertEqual(expected, astnode_to_latex(ast, mathrm_variables))

    def test_none_returns_empty_string(self):
        self.assertEqual("", astnode_to_latex(None))

    def test_constants_and_names(self):
        cases = {
            "x": "x",
            "var_name": r"var\_name",
            "42": "42",
            "1.25": "1.25",
            "1e-3": r"1.0\times 10^{-3}",
            "pi": r"\pi",
            "e": "e",
            "true": r"\mathrm{true}",
            "false": r"\mathrm{false}",
        }
        for formula, expected in cases.items():
            with self.subTest(formula=formula):
                self.assert_formula(formula, expected, mathrm_variables=False)

    def test_arithmetic_operators(self):
        cases = {
            "x + y": r"(x + y)",
            "-x": r"-x",
            "x - y": r"(x - y)",
            "x * y": r"x \cdot y",
            "x / y": r"\frac{x}{y}",
            "x^2": r"{x}^{2}",
            "pow(BW, 0.75)": r"{BW}^{0.75}",
        }
        for formula, expected in cases.items():
            with self.subTest(formula=formula):
                self.assert_formula(formula, expected, mathrm_variables=False)

    def test_ast_function_power_node(self):
        node = ls.ASTNode(ls.AST_FUNCTION_POWER)
        base = ls.ASTNode(ls.AST_NAME)
        base.setName("x")
        exponent = ls.parseL3Formula("0.75")
        node.addChild(base)
        node.addChild(exponent)

        self.assertEqual(r"{\mathrm{x}}^{0.75}", astnode_to_latex(node))
        self.assertEqual(r"{x}^{0.75}", astnode_to_latex(node, mathrm_variables=False))

    def test_relational_operators(self):
        cases = {
            "x == y": r"(x = y)",
            "x != y": r"(x \neq y)",
            "x < y": r"(x < y)",
            "x <= y": r"(x \leq y)",
            "x > y": r"(x > y)",
            "x >= y": r"(x \geq y)",
        }
        for formula, expected in cases.items():
            with self.subTest(formula=formula):
                self.assert_formula(formula, expected, mathrm_variables=False)

    def test_logical_operators(self):
        cases = {
            "x && y": r"(x \land y)",
            "x || y": r"(x \lor y)",
            "!x": r"\neg x",
        }
        for formula, expected in cases.items():
            with self.subTest(formula=formula):
                self.assert_formula(formula, expected, mathrm_variables=False)

    def test_mathematical_functions(self):
        cases = {
            "abs(x)": r"\left|x\right|",
            "exp(x)": r"\exp\left(x\right)",
            "ln(x)": r"\ln\left(x\right)",
            "sin(x)": r"\sin\left(x\right)",
            "cos(x)": r"\cos\left(x\right)",
            "tan(x)": r"\tan\left(x\right)",
            "arcsin(x)": r"\arcsin\left(x\right)",
            "arccos(x)": r"\arccos\left(x\right)",
            "arctan(x)": r"\arctan\left(x\right)",
            "floor(x)": r"\lfloor x \rfloor",
            "ceil(x)": r"\lceil x \rceil",
            "min(x, y)": r"\min\left(x, y\right)",
            "max(x, y, z)": r"\max\left(x, y, z\right)",
        }
        for formula, expected in cases.items():
            with self.subTest(formula=formula):
                self.assert_formula(formula, expected, mathrm_variables=False)

    def test_root_and_log_functions(self):
        cases = {
            "root(x)": r"\sqrt{x}",
            "root(3, x)": r"\sqrt[3]{x}",
            "log(x)": r"\log_{10}\left(x\right)",
            "log(2, x)": r"\log_{2}\left(x\right)",
        }
        for formula, expected in cases.items():
            with self.subTest(formula=formula):
                self.assert_formula(formula, expected, mathrm_variables=False)

    def test_composite_expressions(self):
        cases = {
            "var_name * (x + y)^2": r"var\_name \cdot {(x + y)}^{2}",            "exp(-x) / (1 + exp(-x))": r"\frac{\exp\left(-x\right)}{(1 + \exp\left(-x\right))}",
            "(a < b) && (c >= d)": r"((a < b) \land (c \geq d))",
            "log(2, abs(x_1 - x_2)) + root(3, x_3)": r"(\log_{2}\left(\left|(x\_1 - x\_2)\right|\right) + \sqrt[3]{x\_3})",
        }
        for formula, expected in cases.items():
            with self.subTest(formula=formula):
                self.assert_formula(formula, expected, mathrm_variables=False)

    def test_variables_in_mathrm_blocks(self):
        ast = ls.parseL3Formula("var_name * (x + y)^2")
        self.assertIsNotNone(ast)
        self.assertEqual(
            r"\mathrm{var\_name} \cdot {(\mathrm{x} + \mathrm{y})}^{2}",
            astnode_to_latex(ast, mathrm_variables=True),
        )

    def test_mathrm_option_does_not_change_functions_or_constants(self):
        ast = ls.parseL3Formula("exp(-x) + pi")
        self.assertIsNotNone(ast)
        self.assertEqual(
            r"(\exp\left(-\mathrm{x}\right) + \pi)",
            astnode_to_latex(ast, mathrm_variables=True),
        )

    def test_piecewise_function(self):
        self.assert_formula(
            "piecewise(x, x > 0, -x)",
            r"\begin{cases}x & \text{if} (x > 0) \\ -x & \text{if} \mathrm{otherwise}\end{cases}",
            mathrm_variables=False
        )

    def test_user_defined_function(self):
        node = ls.ASTNode(ls.AST_FUNCTION)
        node.setName("myFunc_name")
        child = ls.ASTNode(ls.AST_NAME)
        child.setName("x")
        node.addChild(child)

        self.assertEqual(
            r"\mathrm{myFunc\_name}\left(x\right)",
            astnode_to_latex(node, mathrm_variables=False)
        )

    def test_fallback_for_unknown_nodes(self):
        unknown_with_child = ls.ASTNode(ls.AST_FUNCTION_DELAY)
        unknown_with_child.addChild(ls.parseL3Formula("x"))
        self.assertEqual(
            r"\mathrm{UNKNOWN}\left(x\right)",
            astnode_to_latex(unknown_with_child, mathrm_variables=False)
        )

        unknown_leaf = ls.ASTNode(ls.AST_FUNCTION_DELAY)
        self.assertEqual(
            r"\mathrm{UNKNOWN}",
            astnode_to_latex(unknown_leaf, mathrm_variables=False)
        )


if __name__ == "__main__":
    unittest.main()
