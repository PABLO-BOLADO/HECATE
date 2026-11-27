"""Runs a program a cell wrote, if the program only computes. Read from standard input."""

#
#
# It is not a sandbox of the operating system and does not claim to be one. It was first a
# list of what a program may not do, and two outside reviewers each wrote, in a few lines, a
# program that passed it and read a file (`from functools import __dict__`, `from fractions
# import sys`, a generator's frame). A list of refusals is not a boundary. This is a list of
# what a program MAY do, and anything not on it is refused before a line is run:
#
# - the statements and expressions of arithmetic and of loops, and nothing that defines a
#   class, deletes, asserts, raises or handles an exception, or awaits;
# - imports of whole modules from a short list, each handed over as a plain namespace of what
#   it holds that is not a module and not private, so that no module leads to another;
# - attributes by name from a list of methods of numbers, texts, lists and dates: an attribute
#   that is not on the list is refused, whatever it is;
# - a short list of builtins, and `print` that stops after a few thousand characters.
#
# A program that computes nothing is refused too: asked for a program, a cell that already
# has an answer in mind writes `print(37)`, and what that prints is the cell's answer said
# twice, not a check of it.
#
# It runs in an empty directory with no environment, with its memory limited where the
# system lets a process limit itself, and the node stops it when it takes too long.
import ast
import builtins
import sys
import types

MODULES = {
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
    "calendar",
}
BUILTINS = {
    "abs", "all", "any", "bin", "bool", "chr", "dict", "divmod", "enumerate", "filter", "float",
    "format", "frozenset", "hex", "int", "isinstance", "iter", "len", "list", "map", "max", "min",
    "next", "oct", "ord", "pow", "range", "repr", "reversed", "round", "set", "slice", "sorted",
    "str", "sum", "tuple", "zip", "complex", "ValueError", "ZeroDivisionError", "Exception",
    "RuntimeError", "TypeError",
}  # fmt: skip
ATTRIBUTES = {
    # texts. Not `format`: a text put together while the program runs reads attributes of what
    # it is given, private ones too, and no reading of the program beforehand sees it (an
    # outside reviewer printed the runner's own `open` that way). An f-string does the same
    # work and is read with the rest of the program.
    "capitalize", "casefold", "center", "count", "endswith", "find", "index", "isalnum",
    "isalpha", "isdigit", "islower", "isnumeric", "isspace", "isupper", "join", "ljust", "lower",
    "lstrip", "partition", "replace", "rfind", "rindex", "rjust", "rpartition", "rsplit", "rstrip",
    "split", "splitlines", "startswith", "strip", "swapcase", "title", "upper", "zfill",
    # lists, sets, dicts, deques
    "append", "appendleft", "clear", "copy", "difference", "discard", "extend", "extendleft", "get",
    "insert", "intersection", "issubset", "issuperset", "items", "keys", "pop", "popitem",
    "popleft", "remove", "reverse", "rotate", "setdefault", "sort", "symmetric_difference",
    "union", "update", "values", "add", "most_common", "elements", "total",
    # numbers
    "bit_length", "conjugate", "denominator", "imag", "is_integer", "numerator", "real",
    "as_integer_ratio", "limit_denominator", "quantize", "sqrt",
    # math
    "ceil", "comb", "cos", "degrees", "dist", "e", "exp", "fabs", "factorial", "floor", "fmod",
    "fsum", "gcd", "hypot", "inf", "isclose", "isfinite", "isinf", "isnan", "isqrt", "lcm", "log",
    "log10", "log2", "modf", "nan", "perm", "pi", "prod", "radians", "sin", "tan", "tau", "trunc",
    # itertools, functools, collections
    "accumulate", "batched", "chain", "combinations", "combinations_with_replacement", "compress",
    "cycle", "dropwhile", "filterfalse", "from_iterable", "groupby", "islice", "pairwise",
    "permutations", "product", "repeat", "starmap", "takewhile", "zip_longest", "reduce", "partial",
    "cache", "lru_cache", "Counter", "OrderedDict", "defaultdict", "deque", "namedtuple",
    # fractions, decimal, statistics, string
    "Fraction", "Decimal", "mean", "median", "median_high", "median_low", "mode", "multimode",
    "pstdev", "pvariance", "stdev", "variance", "ascii_letters", "ascii_lowercase",
    "ascii_uppercase", "digits", "punctuation",
    # re
    "compile", "end", "escape", "findall", "finditer", "fullmatch", "group", "groups", "match",
    "search", "span", "start", "sub", "subn", "I", "IGNORECASE", "M", "MULTILINE",
    # dates
    "date", "datetime", "time", "timedelta", "combine", "day", "days", "fromisoformat", "hour",
    "isoformat", "isoweekday", "microsecond", "minute", "month", "second", "seconds", "strftime",
    "strptime", "total_seconds", "weekday", "year", "isleap", "monthrange", "leapdays", "day_name",
    "month_name", "max", "min",
}  # fmt: skip
NODES = (
    ast.Module, ast.Expr, ast.Assign, ast.AugAssign, ast.AnnAssign, ast.For, ast.While, ast.If,
    ast.Break, ast.Continue, ast.Pass, ast.FunctionDef, ast.Return, ast.Lambda, ast.arguments,
    ast.arg, ast.keyword, ast.Import, ast.ImportFrom, ast.alias, ast.BoolOp, ast.BinOp,
    ast.UnaryOp, ast.IfExp,
    ast.Dict, ast.Set, ast.List, ast.Tuple, ast.ListComp, ast.SetComp, ast.DictComp,
    ast.GeneratorExp, ast.comprehension, ast.Compare, ast.Call, ast.JoinedStr, ast.FormattedValue,
    ast.Constant, ast.Attribute, ast.Subscript, ast.Slice, ast.Starred, ast.Name, ast.Load,
    ast.Store, ast.NamedExpr, ast.operator, ast.unaryop, ast.boolop, ast.cmpop, ast.expr_context,
    # `raise`: a program that finds no rule says so and stops, and it is counted as failed. There
    # is no `try`: nothing a program raises is ever in its hands. Every program written for a
    # sequence on banks 24 and 25 was refused for this one word (report, 23.47).
    ast.Raise,
)  # fmt: skip
# What a program that computes has at least one of.
COMPUTES = (
    ast.BinOp, ast.Compare, ast.Subscript, ast.For, ast.While, ast.ListComp, ast.SetComp,
    ast.DictComp, ast.GeneratorExp, ast.AugAssign,
)  # fmt: skip
# Calling these is not computing: `ValueError(0)` on a line of its own before `print(37)`
# passed as a program that computes (an outside reviewer's).
NOT_A_COMPUTATION = (
    "print",
    "str",
    "ValueError",
    "ZeroDivisionError",
    "Exception",
    "RuntimeError",
    "TypeError",
)
PRINTED_AT_MOST = 4000
PROGRAM_AT_MOST = 20000
MEMORY_AT_MOST = 512 * 1024 * 1024


def is_the_main_idiom(node):
    """`__name__ == "__main__"`: a comparison every program may end with, and no computation."""
    return (
        isinstance(node, ast.Compare)
        and isinstance(node.left, ast.Name)
        and node.left.id == "__name__"
    )


def refused(tree, known):
    """Why a program is not run, or None. `known`: the names it may read besides its own."""
    own = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.arg)):
            own.add(node.name if isinstance(node, ast.FunctionDef) else node.arg)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            own.add(node.id)
        elif isinstance(node, ast.alias):
            own.add(node.asname or node.name)
    for node in ast.walk(tree):
        if not isinstance(node, NODES):
            return type(node).__name__
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name not in MODULES:
                    return "import " + alias.name
                if (alias.asname or alias.name).startswith("_"):
                    return "import as " + str(alias.asname)
        elif isinstance(node, ast.ImportFrom):
            if node.level or node.module not in MODULES:
                return "from " + str(node.module)
            for alias in node.names:
                if alias.name not in ATTRIBUTES or (alias.asname or "").startswith("_"):
                    return f"from {node.module} import {alias.name}"
        elif isinstance(node, ast.Attribute):
            if node.attr not in ATTRIBUTES:
                return "." + node.attr
        elif isinstance(node, ast.Name):
            # `if __name__ == "__main__":` is how a program that only computes often ends.
            if node.id == "__name__" and isinstance(node.ctx, ast.Load):
                continue
            if node.id == "_":
                continue
            if node.id.startswith("_") or (node.id not in own and node.id not in known):
                return node.id
        elif isinstance(node, (ast.FunctionDef, ast.arg)):
            name = node.name if isinstance(node, ast.FunctionDef) else node.arg
            if name.startswith("_") or (isinstance(node, ast.FunctionDef) and node.decorator_list):
                return name
        elif isinstance(node, ast.keyword):
            if node.arg is not None and node.arg.startswith("_"):
                return node.arg
        elif isinstance(node, ast.Constant):
            # A text may not spell what the names above may not: a format reads attributes too.
            if node.value == "__main__":
                continue
            if isinstance(node.value, str) and ("__" in node.value or "._" in node.value):
                return "a text that spells a private name"
            if isinstance(node.value, bytes):
                return "bytes"
    defined = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    if not any(
        (isinstance(node, COMPUTES) and not is_the_main_idiom(node))
        or (
            # A call of something the program did not define itself, and that is not `print`.
            isinstance(node, ast.Call)
            and (
                isinstance(node.func, ast.Attribute)
                or (
                    isinstance(node.func, ast.Name)
                    and node.func.id not in defined
                    and node.func.id not in NOT_A_COMPUTATION
                )
            )
        )
        for node in ast.walk(tree)
    ):
        return "it computes nothing: it prints what was written into it"
    return None


def a_namespace(module):
    """What a module holds that is neither a module nor private: no module leads to another."""
    return types.SimpleNamespace(
        **{
            name: value
            for name, value in vars(module).items()
            if not name.startswith("_") and not isinstance(value, types.ModuleType)
        }
    )


def limit_on_windows():
    """Put this process in a job of its own: so much memory, and no process started from it."""
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = (
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        )

    class Extended(ctypes.Structure):
        _fields_ = (
            ("Basic", Basic),
            ("Io", ctypes.c_uint64 * 6),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        )

    kernel = ctypes.WinDLL("kernel32")
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes = (
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
    )
    kernel.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    limits = Extended()
    # Memory a process, one process in the job, and the job dies with its last handle.
    limits.Basic.LimitFlags = 0x100 | 0x8 | 0x2000
    limits.Basic.ActiveProcessLimit = 1
    limits.ProcessMemoryLimit = MEMORY_AT_MOST
    job = kernel.CreateJobObjectW(None, None)
    kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits))
    kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess())


def main():
    source = sys.stdin.read(PROGRAM_AT_MOST + 1)
    if len(source) > PROGRAM_AT_MOST:
        sys.stderr.write("refused: the program is too long\n")
        return 4
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        sys.stderr.write(f"not a program: {type(error).__name__}\n")
        return 3
    why = refused(tree, BUILTINS | {"print"})
    if why is not None:
        sys.stderr.write(f"refused: {why}\n")
        return 4
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_AT_MOST, MEMORY_AT_MOST))
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    except Exception:  # noqa: BLE001
        # No `resource`: Windows, where a process is limited by the job it is put in.
        try:  # noqa: SIM105
            limit_on_windows()
        except Exception:  # noqa: BLE001,S110
            # A system that does not let a process limit itself: the node's clock stops it.
            pass

    printed = [0]
    real_print = print

    def a_print(*values, sep=" ", end="\n"):
        text = sep.join(str(value) for value in values) + end
        printed[0] += len(text)
        if printed[0] > PRINTED_AT_MOST:
            raise OverflowError("printed too much")
        real_print(text, end="")

    def only_these(name, globals=None, locals=None, fromlist=(), level=0):
        # What the program itself imports was read before it ran and is on the list. Anything
        # else arriving here is the interpreter importing for itself (a date being read from a
        # text imports what reads it), and no name of the program can call this.
        if name in MODULES and not level:
            return a_namespace(__import__(name))
        return __import__(name, globals, locals, fromlist, level)

    safe = {name: getattr(builtins, name) for name in BUILTINS}
    safe["print"] = a_print
    safe["__import__"] = only_these
    scope = {"__builtins__": safe, "__name__": "__main__"}
    try:
        exec(compile(tree, "<program>", "exec"), scope)  # noqa: S102
    except BaseException as error:  # noqa: BLE001
        sys.stderr.write(f"failed: {type(error).__name__}\n")
        return 5
    return 0


sys.exit(main())
