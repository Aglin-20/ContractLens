
import ast
import json
import argparse
from pathlib import Path

# Folders that should not be scanned
IGNORED_FOLDERS = {
    "venv",
    ".venv",
    ".git",
    "__pycache__",
    "node_modules"
}

class CodeAnalyzer(ast.NodeVisitor):

    def __init__(self):
        self.functions = []
        self.classes = []
        self.imports = []
        self.function_calls = []

    # Identify functions
    def visit_FunctionDef(self, node):
        self.functions.append({
            "name": node.name,
            "line": node.lineno
        })
        self.generic_visit(node)

    # Identify asynchronous functions
    def visit_AsyncFunctionDef(self, node):
        self.functions.append({
            "name": node.name,
            "line": node.lineno
        })
        self.generic_visit(node)

    # Identify classes
    def visit_ClassDef(self, node):
        self.classes.append({
            "name": node.name,
            "line": node.lineno
        })
        self.generic_visit(node)

    # Identify normal imports
    def visit_Import(self, node):
        for item in node.names:
            self.imports.append(item.name)

    # Identify from-import statements
    def visit_ImportFrom(self, node):
        module = node.module or ""

        self.imports.append(module)

    # Identify function calls
    def visit_Call(self, node):
        if isinstance(node.func, ast.Name):
            name = node.func.id

        elif isinstance(node.func, ast.Attribute):
            name = node.func.attr

        else:
            name = "unknown"

        self.function_calls.append({
            "name": name,
            "line": node.lineno
        })

        self.generic_visit(node)

def analyze_file(file_path):

    try:
        source_code = file_path.read_text(encoding="utf-8")
        syntax_tree = ast.parse(source_code)

        analyzer = CodeAnalyzer()
        analyzer.visit(syntax_tree)

        return {
            "file": str(file_path),
            "status": "success",
            "functions": analyzer.functions,
            "classes": analyzer.classes,
            "imports": analyzer.imports,
            "function_calls": analyzer.function_calls
        }

    except SyntaxError as error:
        return {
            "file": str(file_path),
            "status": "syntax_error",
            "error": str(error)
        }

    except UnicodeDecodeError:
        return {
            "file": str(file_path),
            "status": "encoding_error"
        }

def scan_project(project_path):

    root = Path(project_path).resolve()

    if not root.is_dir():
        raise ValueError("The project path is not a directory.")

    results = []

    for file_path in sorted(root.rglob("*.py")):

        if any(
            part in IGNORED_FOLDERS
            for part in file_path.parts
        ):
            continue

        result = analyze_file(file_path)
        results.append(result)

    return results

def main():

    parser = argparse.ArgumentParser(
        description="ContractLens Python Code Scanner"
    )

    parser.add_argument(
        "project_path",
        nargs="?",
        default=".",
        help="Path to the Python project"
    )

    args = parser.parse_args()

    results = scan_project(args.project_path)

    report = {
        "total_files": len(results),
        "successful_files": sum(
            item["status"] == "success"
            for item in results
        ),
        "files": results
    }

    print(json.dumps(report, indent=4))

if __name__ == "__main__":
    main()