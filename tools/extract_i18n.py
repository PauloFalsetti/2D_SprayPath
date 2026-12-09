"""Lista os textos da interface (gui.py, dialogs.py, preflight/session/planner mensagens) que precisam de tradução."""
import ast
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
HELPERS = {"T": [0], "_row": [1], "_combo": [1], "_check": [1], "_text": [1], "_button": [1], "_section": [0],
           "_entry": [1], "showinfo": [0, 1], "showerror": [0, 1], "askyesno": [0, 1]}
KW = {"tip", "text"}


def literal(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return None
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = literal(node.left), literal(node.right)
        return a + b if a is not None and b is not None else None
    return None


def strings(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            name = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", None)
            for i in HELPERS.get(name, []):
                if i < len(n.args) and literal(n.args[i]):
                    out.add(literal(n.args[i]))
            for kw in n.keywords:
                if kw.arg in KW and literal(kw.value) and name in ("_row", "_combo", "_check", "ToolTip", "Label",
                                                                    "_entry", "_button"):
                    out.add(literal(kw.value))
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in (
                "SHAPES", "AREA_MODES", "PATTERNS", "SPRAY_MODES", "DIR_TEXT", "DIR_SHORT") for t in n.targets):
            for c in ast.walk(n.value):
                if isinstance(c, ast.Constant) and isinstance(c.value, str):
                    out.add(c.value)
    return out


def collect():
    found = set()
    for f in ("gui.py", "dialogs.py"):
        found |= strings(os.path.join(ROOT, "spraypath", f))
    return {s for s in found if any(c.isalpha() for c in s)}


if __name__ == "__main__":
    sys.path.insert(0, ROOT)
    from spraypath.i18n_pt import PT  # noqa: E402
    allf = sorted(collect())
    missing = [s for s in allf if s not in PT]
    print(f"{len(allf)} strings, {len(missing)} without translation")
    for s in missing:
        print(repr(s))
