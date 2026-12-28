"""Step 2: turn facts about classes into a map of modules.

The map is a graph: each dot is a module, and an arrow from `orders` to
`stock` means "orders needs stock". Each arrow counts how many imports and
method calls cause it. More of them means the two are harder to separate.
"""

from dataclasses import dataclass, field

import networkx as nx

from figtree.java_reader import JavaClass


@dataclass
class Table:
    name: str
    owner: str  # the module that declares it
    used_by: set[str] = field(default_factory=set)  # other modules that touch it


@dataclass
class CodeMap:
    graph: nx.DiGraph
    tables: list[Table]


def build_map(classes: list[JavaClass], modules_in: str) -> CodeMap:
    """Build the map. `modules_in` is the package that holds one sub-package per module."""
    by_name = {c.full_name: c for c in classes}
    module_of = {c.full_name: module_name(c.package, modules_in) for c in classes}

    graph = nx.DiGraph()
    for c in classes:
        module = module_of[c.full_name]
        if module not in graph:
            graph.add_node(module, classes=0)
        graph.nodes[module]["classes"] += 1

    tables = {
        c.full_name: Table(c.table, module_of[c.full_name]) for c in classes if c.table
    }

    for c in classes:
        source = module_of[c.full_name]
        known = _known_types(c, by_name)

        for target_name in known.values():
            target = module_of[target_name]
            if target != source:
                _add(graph, source, target, "imports")

            # A table is touched through its entity class or its repository.
            target_class = by_name[target_name]
            entity = target_name
            if target_class.repository_of:
                entity = _known_types(target_class, by_name).get(target_class.repository_of)
            if entity in tables and tables[entity].owner != source:
                tables[entity].used_by.add(source)

        for object_name, _method in c.calls:
            target_name = known.get(c.fields.get(object_name, ""))
            if target_name and module_of[target_name] != source:
                _add(graph, source, module_of[target_name], "calls")

    return CodeMap(graph, sorted(tables.values(), key=lambda t: t.name))


def module_name(package: str, modules_in: str) -> str:
    """`shop.modules.stock.service` with modules in `shop.modules` is `stock`.

    Code outside that package, such as `shop.security`, is shared code. It
    gets brackets, `(security)`, so it is not mistaken for a business module.
    """
    if package.startswith(modules_in + "."):
        return package.removeprefix(modules_in + ".").split(".")[0]
    parent = modules_in.rpartition(".")[0]
    if parent and package.startswith(parent + "."):
        return f"({package.removeprefix(parent + '.').split('.')[0]})"
    return "(root)"


def _known_types(c: JavaClass, by_name: dict[str, JavaClass]) -> dict[str, str]:
    """Map short class names to full names, for this app's own classes only."""
    known = {}
    # Classes in the same package, or from "import x.*", need no import line of their own.
    for package in [c.package, *c.wildcard_imports]:
        for short_name in c.types_used:
            if f"{package}.{short_name}" in by_name:
                known[short_name] = f"{package}.{short_name}"
    for full_name in c.imports:
        if full_name in by_name:
            known[full_name.rpartition(".")[2]] = full_name
    known.pop(c.name, None)
    return known


def _add(graph: nx.DiGraph, source: str, target: str, kind: str) -> None:
    if not graph.has_edge(source, target):
        graph.add_edge(source, target, imports=0, calls=0)
    graph.edges[source, target][kind] += 1
