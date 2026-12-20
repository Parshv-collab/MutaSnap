"""AST mutation engine for MutaSnap."""
import ast
from collections import namedtuple
import copy

Site = namedtuple("Site", "idx kind arg lineno orig")

OP_SWAP = {
    ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
    ast.Eq: ast.NotEq, ast.NotEq: ast.Eq,
    ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult,
    ast.And: ast.Or, ast.Or: ast.And,
}


def _skip_ids(tree):
    # Collect node identities for subtrees that must never be mutated: __main__ guards,
    # docstrings, and type annotations (string constants have no mutation operator).
    skip, docs = set(), (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    for n in ast.walk(tree):
        if isinstance(n, ast.If) and ast.unparse(n.test) in ("__name__ == '__main__'", "'__main__' == __name__"):
            skip.update(id(x) for x in ast.walk(n))
        if isinstance(n, docs) and ast.get_docstring(n, clean=False) is not None:
            skip.update(id(x) for x in ast.walk(n.body[0]))
        for attr in ("annotation", "returns"):
            if (sub := getattr(n, attr, None)) is not None:
                skip.update(id(x) for x in ast.walk(sub))
    return skip


def _replace_node(root, target, replacement):
    ast.copy_location(replacement, target)
    for parent in ast.walk(root):
        for field, val in ast.iter_fields(parent):
            if val is target:
                setattr(parent, field, replacement)
                return replacement
            if isinstance(val, list) and target in val:
                val[val.index(target)] = replacement
                return replacement


def _site_specs(n):
    if isinstance(n, ast.Compare):
        return [("cmp", i) for i, op in enumerate(n.ops) if type(op) in OP_SWAP]
    if isinstance(n, (ast.BinOp, ast.BoolOp)) and type(n.op) in OP_SWAP:
        return [("op", None)]
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
        return [("del_not", None)]
    if isinstance(n, (ast.If, ast.While)) and not (
        # Skip already-negated tests to avoid producing equivalent double-negations.
        isinstance(n.test, ast.UnaryOp) and isinstance(n.test.op, ast.Not)
    ):
        return [("neg_test", None)]
    if isinstance(n, ast.Constant):
        # Check bool before int because bool subclasses int in Python (True == 1, False == 0).
        if isinstance(n.value, bool):
            return [("bool", None)]
        if isinstance(n.value, int) and n.value in (0, 1):
            return [("int", None)]
    if isinstance(n, ast.Return) and n.value is not None:
        if not (isinstance(n.value, ast.Constant) and n.value.value is None):
            return [("ret_none", None)]
    if isinstance(n, (ast.Assign, ast.AugAssign)) or (
        isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)
    ):
        return [("del_stmt", None)]
    return []


def find_sites(src, allowed_lines):
    """Return list of Site(idx, kind, arg, lineno, orig) for mutable AST sites."""
    tree = ast.parse(src)
    skip, sites = _skip_ids(tree), []
    for idx, node in enumerate(ast.walk(tree)):
        ln = getattr(node, "lineno", None)
        if ln is not None and id(node) not in skip and (allowed_lines is None or ln in allowed_lines):
            for kind, arg in _site_specs(node):
                # Record original line number and source text before ast.unparse reformats the file.
                seg = ast.get_source_segment(src, node.test if kind == "neg_test" else node)
                sites.append(Site(idx, kind, arg, ln, " ".join((seg or "").split())))
    return sites


def make_mutant(src, site):
    """Apply site to a fresh AST copy and return (mutated_src, mut_seg) or None."""
    # Mutate a fresh deep copy per site so earlier mutations never leak into later mutants.
    tree = copy.deepcopy(ast.parse(src))
    node = list(ast.walk(tree))[site.idx]
    if site.kind == "cmp":
        node.ops[site.arg] = OP_SWAP[type(node.ops[site.arg])]()
    elif site.kind == "op":
        node.op = OP_SWAP[type(node.op)]()
    elif site.kind == "del_not":
        node = _replace_node(tree, node, node.operand)
    elif site.kind == "neg_test":
        node.test = ast.UnaryOp(op=ast.Not(), operand=node.test)
        node = node.test
    elif site.kind in ("bool", "int"):
        node.value = (not node.value) if site.kind == "bool" else (1 - node.value)
    elif site.kind == "ret_none":
        node.value = ast.Constant(value=None)
    else:
        node = _replace_node(tree, node, ast.Pass())
    mut_src = ast.unparse(tree)
    try:
        compile(mut_src, "<mutant>", "exec")
    except SyntaxError:
        return None
    return mut_src, " ".join(ast.unparse(node).split())
