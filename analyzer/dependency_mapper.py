
import ast
import json
import argparse
from pathlib import Path
import networkx as nx

def get_module_name(file_path, project_root):
    """
    Convert a Python file path into a module name.
    Example: helper.py -> helper
    """

    relative_path = file_path.relative_to(project_root)

    parts = list(relative_path.with_suffix("").parts)

    if parts[-1] == "__init__":
        parts.pop()

    return ".".join(parts)

def extract_imports(file_path):
    """Extract imported module names from a Python file."""

    try:
        source = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source)

    except (SyntaxError, UnicodeDecodeError, OSError):
        return []

    imports = []

    for node in ast.walk(tree):

        if isinstance(node, ast.Import):

            for item in node.names:
                imports.append(item.name)

        elif isinstance(node, ast.ImportFrom):

            # Ignore relative imports in this first version.
            if node.level == 0 and node.module:
                imports.append(node.module)

    return imports

def build_dependency_graph(project_path):

    root = Path(project_path).resolve()

    if not root.is_dir():
        raise ValueError("Project directory does not exist.")

    ignored = {
        "venv", ".venv", ".git",
        "__pycache__", "node_modules"
    }

    python_files = sorted(
        file for file in root.rglob("*.py")
        if not any(part in ignored for part in file.parts)
    )

    # Map module names to their files.
    module_map = {}

    for file in python_files:
        module_name = get_module_name(file, root)
        module_map[module_name] = file

    graph = nx.DiGraph()

    # Add every project file as a graph node.
    for module_name, file in module_map.items():
        graph.add_node(
            module_name,
            file=str(file)
        )

    # Connect files based on their imports.
    for module_name, file in module_map.items():

        imported_modules = extract_imports(file)

        for imported in imported_modules:

            # Match the imported module to a project file.
            if imported in module_map:
                graph.add_edge(
                    module_name,
                    imported
                )

            # Also support imports from a project package.
            else:
                parent_module = imported

                while "." in parent_module:
                    parent_module = parent_module.rsplit(".", 1)[0]

                    if parent_module in module_map:
                        graph.add_edge(
                            module_name,
                            parent_module
                        )
                        break

    return graph

def generate_report(graph):

    report = {
        "total_files": graph.number_of_nodes(),
        "total_dependencies": graph.number_of_edges(),
        "files": []
    }

    for node in sorted(graph.nodes):

        dependencies = sorted(graph.successors(node))

        report["files"].append({
            "module": node,
            "depends_on": dependencies
        })

    return report

def main():

    parser = argparse.ArgumentParser(
        description="ContractLens Dependency Mapper"
    )

    parser.add_argument(
        "project_path",
        nargs="?",
        default="."
    )

    args = parser.parse_args()

    graph = build_dependency_graph(args.project_path)

    report = generate_report(graph)

    print(json.dumps(report, indent=4))

if __name__ == "__main__":
    main()