"""Compare the tables in docs/ with the source.

Reads the source as an AST and imports nothing from the package.
"""
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "mycroft_classic_listener"
# The expression that holds the `listener` section, per module.
SECTIONS = {
    "listener.py": "self.config",
    "mic.py": "listener_config",
    "service.py": "config.get('listener')",
}


def tree(name):
    return ast.parse((PKG / name).read_text(encoding="utf-8"))


def constant(node):
    return isinstance(node, ast.Constant) and isinstance(node.value, str)


def code_keys():
    """Return {key: {default, ...}} for each read of the `listener` section."""
    keys = {}
    for module, section in SECTIONS.items():
        for node in ast.walk(tree(module)):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "get" and node.args and constant(node.args[0])
                    and ast.unparse(node.func.value) == section):
                default = "none"
                if len(node.args) > 1:
                    arg = node.args[1]
                    default = (json.dumps(arg.value) if isinstance(arg, ast.Constant)
                               else ast.unparse(arg))
                keys.setdefault(node.args[0].value, set()).add(default)
            if (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Subscript)
                    and ast.unparse(node.value.value) == section):
                key = f"{node.value.slice.value}.{node.slice.value}"
                keys.setdefault(key, set()).add("none")
    return keys


def code_topics():
    """Return (handled, emitted) names as the code writes them."""
    handled, emitted = set(), set()
    for node in ast.walk(tree("service.py")):
        if not isinstance(node, ast.Call):
            continue
        func = ast.unparse(node.func)
        if func == "bus.on":
            arg = node.args[0]
            handled.add(arg.value if constant(arg) else ast.unparse(arg))
        elif func == "Message":
            arg = node.args[0]
            emitted.add(arg.value if constant(arg) else ast.unparse(arg))
        elif func == "event.response":
            emitted.add("response")
        elif func == "EnclosureAPI(bus).reset":
            emitted.add("EnclosureAPI.reset")
    return handled, emitted


def rows(page, heading):
    """Return the cells of each body row of the table under `heading`."""
    text = (ROOT / "docs" / page).read_text(encoding="utf-8")
    section = text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
    table = [line for line in section.splitlines() if line.startswith("|")]
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in table[2:]]


def speak_is_dead():
    """True while nothing calls the only method that sends `speak` to the loop."""
    return not any(isinstance(n, ast.Attribute) and n.attr == "__speak"
                   for n in ast.walk(tree("listener.py")))


def bare(cell):
    return cell.strip("`")


def main():
    errors = []

    keys = code_keys()
    documented = {bare(r[0]): bare(r[1]) for r in rows("configuration.md", "Keys under `listener`")}
    for key in sorted(set(keys) | set(documented)):
        if key not in documented:
            errors.append(f"configuration.md: no row for `{key}`")
        elif key not in keys:
            errors.append(f"configuration.md: the code does not read `{key}`")
        elif documented[key] not in keys[key]:
            errors.append(f"configuration.md: `{key}` default is {sorted(keys[key])}, "
                          f"not {documented[key]}")
    print(f"listener keys: {len(keys)} in the code, {len(documented)} in the page")

    # The literal value of each spec topic is what the unit tests assert.
    tests = (ROOT / "test" / "unittests" / "test_service_handlers.py").read_text(encoding="utf-8")
    handled, emitted = code_topics()
    if speak_is_dead():
        emitted.discard("speak")
        print("not listed: speak (no code path sends it)")
    for heading, names in (("Handled", handled), ("Emitted", emitted)):
        table = rows("bus-messages.md", heading)
        documented = {bare(r[2]) for r in table}
        for name in sorted(names - documented):
            errors.append(f"bus-messages.md {heading}: no row for {name}")
        for name in sorted(documented - names):
            errors.append(f"bus-messages.md {heading}: the code has no {name}")
        for row in table:
            topic, name = bare(row[0]), bare(row[2])
            if name.startswith("SpecMessage."):
                if f'"{topic}"' not in tests:
                    errors.append(f"bus-messages.md: the tests do not assert {topic}")
            elif name not in ("response", "EnclosureAPI.reset") and topic != name:
                errors.append(f"bus-messages.md: topic {topic} differs from {name}")
        print(f"{heading.lower()} topics: {len(names)} in the code, {len(table)} in the page")

    for error in errors:
        print(error)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
