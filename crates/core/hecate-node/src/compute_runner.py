# Runs a program a cell wrote, if the program only computes. Read from standard input.
#
# It is not a sandbox of the operating system and does not claim to be one. It refuses what a
# computation does not need: any import outside a short list of modules that only compute,
# names that open files, run code from text or reach the interpreter, and any attribute that
# starts with an underscore (the way out of every restriction written in Python). What is
# left runs with a short list of builtins, in an empty directory, with no environment, and
# is stopped by the node when it takes too long.
import ast
import builtins
import sys

ALLOWED = {
    "math",
    "itertools",
    "datetime",
    "collections",
    "re",
    "fractions",
    "decimal",
    "string",
    "functools",
    "statistics",
    "operator",
    "calendar",
}
FORBIDDEN = {
    "open",
    "exec",
    "eval",
    "compile",
    "__import__",
    "input",
    "globals",
    "locals",
    "vars",
    "getattr",
    "setattr",
    "delattr",
    "breakpoint",
    "exit",
    "quit",
    "help",
    "memoryview",
}


def refused(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in ALLOWED:
                    return "import " + alias.name
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] not in ALLOWED or node.level:
                return "import from " + str(node.module)
        elif isinstance(node, ast.Name) and node.id in FORBIDDEN:
            return node.id
        elif isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            return "." + node.attr
    return None


def main():
    source = sys.stdin.read()
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        sys.stderr.write("not a program: %s\n" % error)
        return 3
    why = refused(tree)
    if why is not None:
        sys.stderr.write("refused: %s\n" % why)
        return 4

    def only_these(name, globals=None, locals=None, fromlist=(), level=0):
        if level or name.split(".")[0] not in ALLOWED:
            raise ImportError("refused: import " + name)
        return __import__(name, globals, locals, fromlist, level)

    safe = {name: getattr(builtins, name) for name in dir(builtins) if name not in FORBIDDEN and not name.startswith("_")}
    safe["__import__"] = only_these
    scope = {"__builtins__": safe, "__name__": "__main__"}
    try:
        exec(compile(tree, "<program>", "exec"), scope)  # noqa: S102
    except Exception as error:  # noqa: BLE001
        sys.stderr.write("failed: %s: %s\n" % (type(error).__name__, error))
        return 5
    return 0


sys.exit(main())
