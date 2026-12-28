"""The command you type: `figtree <folder> --modules-in <package>`."""

import argparse
from pathlib import Path

from figtree.code_map import CodeMap, build_map
from figtree.java_reader import read_folder


def main() -> None:
    parser = argparse.ArgumentParser(description="Map the modules of a Java monolith.")
    parser.add_argument("folder", type=Path, help="the folder with the Java code, such as src/main/java")
    parser.add_argument(
        "--modules-in",
        required=True,
        metavar="PACKAGE",
        help="the package that holds the modules, such as com.shop.modules",
    )
    args = parser.parse_args()

    if not args.folder.is_dir():
        parser.error(f"{args.folder} is not a folder")
    classes = read_folder(args.folder)
    if not any(c.package.startswith(args.modules_in + ".") for c in classes):
        parser.error(f"no Java classes found inside the package {args.modules_in}")
    print(report(build_map(classes, args.modules_in)))


def report(code_map: CodeMap) -> str:
    graph = code_map.graph
    lines = ["MODULES (fewest users first)"]
    # A module that few others use is easier to move out.
    for module in sorted(graph, key=lambda m: (graph.in_degree(m), m)):
        lines.append(
            f"  {module:<18}{graph.nodes[module]['classes']:>4} classes"
            f"   used by {graph.in_degree(module):>2}   uses {graph.out_degree(module):>2}"
        )

    lines += ["", "WHO NEEDS WHOM (strongest first)"]
    edges = sorted(graph.edges(data=True), key=lambda e: (-e[2]["imports"] - e[2]["calls"], e[0], e[1]))
    for source, target, why in edges:
        lines.append(f"  {source:<18}-> {target:<18}{why['imports']:>4} imports {why['calls']:>4} calls")

    lines += ["", "TABLES"]
    for table in code_map.tables:
        others = ", ".join(sorted(table.used_by)) or "nobody else"
        lines.append(f"  {table.name:<28}owner {table.owner:<16}also used by {others}")
    return "\n".join(lines)
