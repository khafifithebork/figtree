"""Step 1: read Java files and collect plain facts about each class.

Tree-sitter turns source code into a tree. For example, `stock.remove(3)`
becomes a "method_invocation" node with two named children: the object
(`stock`) and the method name (`remove`). We walk that tree and write down
what we find. Nothing here decides how to split the app.
"""

from dataclasses import dataclass, field
from pathlib import Path

import tree_sitter_java
from tree_sitter import Language, Node, Parser

PARSER = Parser(Language(tree_sitter_java.language()))

TYPE_DECLARATIONS = {
    "class_declaration",
    "interface_declaration",
    "enum_declaration",
    "record_declaration",
    "annotation_type_declaration",
}


@dataclass
class JavaClass:
    """What we know about one Java file, named after its main class."""

    package: str
    name: str
    imports: list[str] = field(default_factory=list)  # "shop.stock.StockService"
    wildcard_imports: list[str] = field(default_factory=list)  # "shop.stock" from "shop.stock.*"
    types_used: set[str] = field(default_factory=set)  # every type name in the file
    fields: dict[str, str] = field(default_factory=dict)  # field name -> its type
    calls: list[tuple[str, str]] = field(default_factory=list)  # (object, method)
    table: str | None = None  # from @Table(name = "...")
    repository_of: str | None = None  # "Product" from JpaRepository<Product, Long>

    @property
    def full_name(self) -> str:
        return f"{self.package}.{self.name}"


def read_folder(folder: Path) -> list[JavaClass]:
    """Read every Java file under a folder."""
    classes = []
    for path in sorted(folder.rglob("*.java")):
        java_class = read_source(path.read_bytes())
        if java_class:
            classes.append(java_class)
    return classes


def read_source(source: bytes) -> JavaClass | None:
    """Read one Java file. Returns None if it declares no class."""
    root = PARSER.parse(source).root_node
    main_type = next((n for n in root.children if n.type in TYPE_DECLARATIONS), None)
    if main_type is None:
        return None

    result = JavaClass(package="", name=_text(main_type.child_by_field_name("name")))
    for node in _walk(root):
        if node.type == "package_declaration":
            result.package = _text(node.named_children[-1])
        elif node.type == "import_declaration":
            _read_import(node, result)
        elif node.type == "type_identifier":
            result.types_used.add(_text(node))
        elif node.type == "field_declaration":
            field_type = _text(node.child_by_field_name("type"))
            for variable in node.children_by_field_name("declarator"):
                result.fields[_text(variable.child_by_field_name("name"))] = field_type
        elif node.type == "method_invocation":
            target = node.child_by_field_name("object")
            if target is not None:
                name = _text(target).removeprefix("this.")
                result.calls.append((name, _text(node.child_by_field_name("name"))))

    result.table = _table_name(main_type)
    result.repository_of = _repository_entity(main_type)
    return result


def _walk(node: Node):
    """Visit a node and everything below it."""
    yield node
    for child in node.children:
        yield from _walk(child)


def _text(node: Node) -> str:
    return node.text.decode()


def _read_import(node: Node, result: JavaClass) -> None:
    name = _text(next(n for n in node.named_children if n.type in ("scoped_identifier", "identifier")))
    is_static = any(n.type == "static" for n in node.children)
    is_wildcard = any(n.type == "asterisk" for n in node.children)
    if is_static:
        # "import static shop.Prices.TAX" is about the class shop.Prices.
        result.imports.append(name if is_wildcard else name.rpartition(".")[0])
    elif is_wildcard:
        result.wildcard_imports.append(name)
    else:
        result.imports.append(name)


def _table_name(main_type: Node) -> str | None:
    """Find "products" in @Table(name = "products") written above the class."""
    modifiers = next((n for n in main_type.children if n.type == "modifiers"), None)
    if modifiers is None:
        return None
    for annotation in modifiers.children:
        if annotation.type != "annotation" or _text(annotation.child_by_field_name("name")) != "Table":
            continue
        for pair in annotation.child_by_field_name("arguments").named_children:
            if pair.type == "element_value_pair" and _text(pair.child_by_field_name("key")) == "name":
                return _text(pair.child_by_field_name("value")).strip('"')
    return None


def _repository_entity(main_type: Node) -> str | None:
    """Find "Product" in `interface ProductRepository extends JpaRepository<Product, Long>`."""
    parents = next((n for n in main_type.children if n.type == "extends_interfaces"), None)
    if parents is None:
        return None
    for node in _walk(parents):
        if node.type == "generic_type" and _text(node.named_children[0]).endswith("Repository"):
            return _text(node.named_children[1].named_children[0])
    return None
