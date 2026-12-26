"""Compare the README and the pages in docs/ with the source.

Reads the source as an AST and imports nothing from the package.
"""
import ast
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "mycroft_classic_listener"
# The expression that holds the `listener` section, per module.
SECTIONS = {
    "listener.py": "self.config",
    "mic.py": "listener_config",
    "service.py": "config.get('listener')",
}
# The expressions that hold the whole configuration, per module.
CONFIGURATION = {
    "listener.py": {"config", "self.config_core"},
    "mic.py": {"self.config"},
    "service.py": {"config"},
}
# Keys outside `listener` that a dependency reads.
READ_ELSEWHERE = {
    "play_wav_cmdline": "ovos_utils/sound.py",
    "play_mp3_cmdline": "ovos_utils/sound.py",
}


def tree(name):
    return ast.parse((PKG / name).read_text(encoding="utf-8"))


def constant(node):
    return isinstance(node, ast.Constant) and isinstance(node.value, str)


def is_get(node):
    """True for a `.get("name", ...)` call."""
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr == "get" and bool(node.args)
            and constant(node.args[0]))


def code_keys():
    """Return {key: {default, ...}} for each read of the `listener` section."""
    keys = {}
    for module, section in SECTIONS.items():
        for node in ast.walk(tree(module)):
            if is_get(node) and ast.unparse(node.func.value) == section:
                default = "none"
                if len(node.args) > 1:
                    arg = node.args[1]
                    default = (json.dumps(arg.value) if isinstance(arg, ast.Constant)
                               else ast.unparse(arg))
                keys.setdefault(node.args[0].value, set()).add(default)
            if (isinstance(node, ast.Subscript)
                    and isinstance(node.value, ast.Subscript)
                    and ast.unparse(node.value.value) == section):
                key = f"{node.value.slice.value}.{node.slice.value}"
                keys.setdefault(key, set()).add("none")
    return keys


def top_level_keys():
    """Return each key that the package reads from the whole configuration."""
    keys = set()
    for module, holders in CONFIGURATION.items():
        for node in ast.walk(tree(module)):
            if is_get(node) and ast.unparse(node.func.value) in holders:
                keys.add(node.args[0].value)
            if (isinstance(node, ast.Subscript) and constant(node.slice)
                    and ast.unparse(node.value) in holders):
                keys.add(node.slice.value)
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


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def rows(page, heading):
    """Return the cells of each body row of the table under `heading`."""
    text = read(f"docs/{page}")
    section = text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
    table = [line for line in section.splitlines() if line.startswith("|")]
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in table[2:]]


def speak_is_dead():
    """True while nothing calls the only method that sends `speak` to the loop."""
    return not any(isinstance(n, ast.Attribute) and n.attr == "__speak"
                   for n in ast.walk(tree("listener.py")))


def open_is_local():
    """True while the `open` handler takes no message."""
    return any(isinstance(n, ast.FunctionDef) and n.name == "handle_open"
               and not n.args.args for n in ast.walk(tree("service.py")))


def bare(cell):
    return cell.strip("`")


def check_readme(errors, keys, table):
    """Compare the README configuration block and start command."""
    text = read("README.md")
    block = json.loads(text.split("```json\n", 1)[1].split("```", 1)[0])
    listener = block.get("listener", {})
    for key, value in listener.items():
        if key not in keys:
            errors.append(f"README.md: the code does not read listener.{key}")
        elif table.get(key) != json.dumps(value):
            errors.append(f"README.md: listener.{key} is {json.dumps(value)}, "
                          f"configuration.md gives {table.get(key)}")
    for key in sorted(set(block) - top_level_keys()):
        errors.append(f"README.md: the code does not read {key}")

    scripts = list(tomllib.loads(read("pyproject.toml"))["project"]["scripts"])
    section = text.split("\n## Start\n", 1)[1]
    start = section.split("```bash\n", 1)[1].split("```", 1)[0]
    if start.split() != scripts:
        errors.append(f"README.md: the start command is {start.strip()}, "
                      f"pyproject.toml declares {scripts}")
    print(f"README.md: {len(listener)} listener keys and the start command compared")


def check_top_level(errors):
    """Compare the table of keys outside `listener` with the reads in the code."""
    read_here = top_level_keys() - {"listener"}
    table = rows("configuration.md", "Keys outside `listener`")
    documented = {bare(r[0]) for r in table}
    for key in sorted(read_here - documented):
        errors.append(f"configuration.md: no row for `{key}` outside `listener`")
    for key in sorted(documented - read_here - set(READ_ELSEWHERE)):
        errors.append(f"configuration.md: the code does not read `{key}` "
                      "outside `listener`")
    print(f"keys outside listener: {len(read_here)} in the code, "
          f"{len(documented)} in the page")
    for key, source in READ_ELSEWHERE.items():
        print(f"NOT_CHECKED: {key}, read by {source}")


def check_pages_topics(errors):
    """Compare the topics of listening.md and index.md with the emitted table."""
    emitted = {bare(r[0]) for r in rows("bus-messages.md", "Emitted")}
    cells = [r[1] for r in rows("listening.md", "STT errors") if r[1] != "none"]
    for topic in map(bare, cells):
        if topic not in emitted:
            errors.append(f"listening.md: the listener does not emit {topic}")
    page = read("docs/index.md")
    diagram = page.split("```mermaid\n", 1)[1].split("```", 1)[0]
    topics = re.findall(r"\[(ovos\.[\w.]+)\]", diagram)
    if not topics:
        errors.append("index.md: the diagram names no topic")
    for topic in topics:
        if topic not in emitted:
            errors.append(f"index.md: the listener does not emit {topic}")
    print(f"listening.md and index.md: {len(cells) + len(topics)} topics compared")


def main():
    errors = []

    keys = code_keys()
    table = rows("configuration.md", "Keys under `listener`")
    documented = {bare(r[0]): bare(r[1]) for r in table}
    conf = {bare(r[0]): bare(r[2]) for r in table}
    for key in sorted(set(keys) | set(documented)):
        if key not in documented:
            errors.append(f"configuration.md: no row for `{key}`")
        elif key not in keys:
            errors.append(f"configuration.md: the code does not read `{key}`")
        elif documented[key] not in keys[key]:
            errors.append(f"configuration.md: `{key}` default is {sorted(keys[key])}, "
                          f"not {documented[key]}")
    print(f"listener keys: {len(keys)} in the code, {len(documented)} in the page")
    check_readme(errors, keys, conf)
    check_top_level(errors)
    check_pages_topics(errors)
    print("NOT_CHECKED: the `ovos-config` column, source ovos_config/mycroft.conf")
    print("NOT_CHECKED: the legacy topic names, source ovos_spec_tools/messages.py")

    # The literal value of each spec topic is what the unit tests assert.
    tests = read("test/unittests/test_service_handlers.py")
    handled, emitted = code_topics()
    if speak_is_dead():
        emitted.discard("speak")
        print("not listed: speak (no code path sends it)")
    if open_is_local():
        handled.discard("open")
        print("not listed: open (a local event of MessageBusClient, not a bus message)")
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
        print(f"{heading.lower()} topics: {len(names)} in the code, "
              f"{len(table)} in the page")

    for error in errors:
        print(error)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
