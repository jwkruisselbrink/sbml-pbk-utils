import libsbml as ls

def astnode_to_latex(node, mathrm_variables=True):
    """Convert an SBML libSBML ASTNode into a LaTeX expression.

    Args:
        node: The libSBML ASTNode to convert.
        mathrm_variables: Render AST name nodes inside ``\\mathrm{}`` blocks.
    """

    if node is None:
        return ""

    t = node.getType()

    # --------------------------------------------------
    # Constants and identifiers
    # --------------------------------------------------

    if t == ls.AST_NAME:
        name = str(node.getName()).replace("_", r"\_")
        if mathrm_variables:
            return r"\mathrm{" + name + "}"
        return name

    if t == ls.AST_INTEGER:
        return str(node.getInteger())

    if t == ls.AST_REAL:
        return str(node.getReal())

    if t == ls.AST_REAL_E:
        return str(node.getMantissa()) + r"\times 10^{" + str(node.getExponent()) + "}"

    if t == ls.AST_CONSTANT_PI:
        return r"\pi"

    if t == ls.AST_CONSTANT_E:
        return r"e"

    if t == ls.AST_CONSTANT_TRUE:
        return r"\mathrm{true}"

    if t == ls.AST_CONSTANT_FALSE:
        return r"\mathrm{false}"

    # --------------------------------------------------
    # Recursive children
    # --------------------------------------------------

    n = node.getNumChildren()
    args = [astnode_to_latex(node.getChild(i), mathrm_variables) for i in range(n)]

    # --------------------------------------------------
    # Arithmetic operators
    # --------------------------------------------------

    if t == ls.AST_PLUS:
        return "(" + " + ".join(args) + ")"

    if t == ls.AST_MINUS:
        if n == 1:
            return "-" + args[0]
        return "(" + " - ".join(args) + ")"

    if t == ls.AST_TIMES:
        return r" \cdot ".join(args)

    if t == ls.AST_DIVIDE:
        return r"\frac{" + args[0] + "}{" + args[1] + "}"

    if t in (ls.AST_POWER, ls.AST_FUNCTION_POWER):
        if n == 2:
            return "{" + args[0] + "}^{" + args[1] + "}"

    # --------------------------------------------------
    # Relational operators
    # --------------------------------------------------

    comparisons = {
        ls.AST_RELATIONAL_EQ: "=",
        ls.AST_RELATIONAL_NEQ: r"\neq",
        ls.AST_RELATIONAL_LT: "<",
        ls.AST_RELATIONAL_LEQ: r"\leq",
        ls.AST_RELATIONAL_GT: ">",
        ls.AST_RELATIONAL_GEQ: r"\geq",
    }

    if t in comparisons:
        return "(" + f" {comparisons[t]} ".join(args) + ")"

    # --------------------------------------------------
    # Logical operators
    # --------------------------------------------------

    if t == ls.AST_LOGICAL_AND:
        return "(" + r" \land ".join(args) + ")"

    if t == ls.AST_LOGICAL_OR:
        return "(" + r" \lor ".join(args) + ")"

    if t == ls.AST_LOGICAL_NOT:
        return r"\neg " + args[0]

    # --------------------------------------------------
    # Mathematical functions
    # --------------------------------------------------

    functions = {
        ls.AST_FUNCTION_ABS: (r"\left|", r"\right|"),
        ls.AST_FUNCTION_EXP: (r"\exp\left(", r"\right)"),
        ls.AST_FUNCTION_LN: (r"\ln\left(", r"\right)"),
        ls.AST_FUNCTION_SIN: (r"\sin\left(", r"\right)"),
        ls.AST_FUNCTION_COS: (r"\cos\left(", r"\right)"),
        ls.AST_FUNCTION_TAN: (r"\tan\left(", r"\right)"),
        ls.AST_FUNCTION_ARCSIN: (r"\arcsin\left(", r"\right)"),
        ls.AST_FUNCTION_ARCCOS: (r"\arccos\left(", r"\right)"),
        ls.AST_FUNCTION_ARCTAN: (r"\arctan\left(", r"\right)"),
        ls.AST_FUNCTION_FLOOR: (r"\lfloor ", r" \rfloor"),
        ls.AST_FUNCTION_CEILING: (r"\lceil ", r" \rceil"),
        ls.AST_FUNCTION_MIN: (r"\min\left(", r"\right)"),
        ls.AST_FUNCTION_MAX: (r"\max\left(", r"\right)"),
    }

    if t in functions:
        left, right = functions[t]
        return left + ", ".join(args) + right

    if t == ls.AST_FUNCTION_ROOT:
        if n == 1:
            return r"\sqrt{" + args[0] + "}"
        return r"\sqrt[" + args[0] + "]{" + args[1] + "}"

    if t == ls.AST_FUNCTION_LOG:
        if n == 1:
            return r"\log_{10}\left(" + args[0] + r"\right)"
        return r"\log_{" + args[0] + r"}\left(" + args[1] + r"\right)"

    if t == ls.AST_FUNCTION_PIECEWISE:
        rows = []
        for i in range(0, n, 2):
            value = args[i]
            condition = args[i + 1] if i + 1 < n else r"\mathrm{otherwise}"
            rows.append(value + r" & \text{if} " + condition)

        return (
            r"\begin{cases}"
            + r" \\ ".join(rows)
            + r"\end{cases}"
        )

    # --------------------------------------------------
    # User-defined functions
    # --------------------------------------------------

    if t == ls.AST_FUNCTION:
        name = str(node.getName()).replace("_", r"\_")
        return r"\mathrm{" + name + r"}\left(" + ", ".join(args) + r"\right)"

    # --------------------------------------------------
    # Fallback
    # --------------------------------------------------

    if n > 0:
        return r"\mathrm{UNKNOWN}\left(" + ", ".join(args) + r"\right)"

    return r"\mathrm{UNKNOWN}"
