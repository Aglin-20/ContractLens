
import ast
import json
import argparse
from pathlib import Path


HTTP_METHODS = {
    "get", "post", "put", "patch", "delete"
}


def get_name(node):
    """Get the name of a Python identifier."""

    if isinstance(node, ast.Name):
        return node.id

    if isinstance(node, ast.Attribute):
        return node.attr

    return None


def extract_models(tree):
    """Extract fields from Pydantic BaseModel classes."""

    models = {}

    for node in ast.walk(tree):

        if not isinstance(node, ast.ClassDef):
            continue

        is_pydantic_model = any(
            get_name(base) == "BaseModel"
            for base in node.bases
        )

        if not is_pydantic_model:
            continue

        fields = []

        for item in node.body:

            if isinstance(item, ast.AnnAssign):
                if isinstance(item.target, ast.Name):
                    fields.append(item.target.id)

        models[node.name] = sorted(set(fields))

    return models


def extract_endpoints(tree, models):
    """Extract FastAPI endpoint information."""

    endpoints = {}

    for node in ast.walk(tree):

        if not isinstance(node, ast.FunctionDef):
            continue

        for decorator in node.decorator_list:

            if not isinstance(decorator, ast.Call):
                continue

            if not isinstance(decorator.func, ast.Attribute):
                continue

            method = decorator.func.attr.lower()

            if method not in HTTP_METHODS:
                continue

            if not decorator.args:
                continue

            path_node = decorator.args[0]

            if not isinstance(path_node, ast.Constant):
                continue

            if not isinstance(path_node.value, str):
                continue

            response_model = None

            for keyword in decorator.keywords:

                if keyword.arg == "response_model":
                    response_model = get_name(keyword.value)

            fields = models.get(response_model, [])

            endpoint_key = f"{method.upper()} {path_node.value}"

            endpoints[endpoint_key] = {
                "method": method.upper(),
                "path": path_node.value,
                "function": node.name,
                "response_model": response_model,
                "response_fields": fields
            }

    return endpoints


def create_snapshot(project_path):

    root = Path(project_path).resolve()

    if not root.is_dir():
        raise ValueError("Project directory does not exist.")

    ignored = {
        "venv", ".venv", ".git",
        "__pycache__", "node_modules"
    }

    snapshot = {
        "project": root.name,
        "models": {},
        "endpoints": {}
    }

    for file_path in sorted(root.rglob("*.py")):

        if any(part in ignored for part in file_path.parts):
            continue

        try:
            source = file_path.read_text(encoding="utf-8")
            tree = ast.parse(source)

        except (SyntaxError, UnicodeDecodeError, OSError):
            continue

        models = extract_models(tree)
        endpoints = extract_endpoints(tree, models)

        for name, fields in models.items():
            snapshot["models"][name] = fields

        for name, details in endpoints.items():
            snapshot["endpoints"][name] = details

    return snapshot


def compare_snapshots(baseline, current):

    findings = []

    old_endpoints = baseline["endpoints"]
    new_endpoints = current["endpoints"]

    # Detect removed endpoints.
    for endpoint in old_endpoints:

        if endpoint not in new_endpoints:

            findings.append({
                "type": "endpoint_removed",
                "severity": "HIGH",
                "endpoint": endpoint,
                "message": "An existing API endpoint was removed."
            })

    # Detect response field changes.
    for endpoint in old_endpoints:

        if endpoint not in new_endpoints:
            continue

        old_fields = set(
            old_endpoints[endpoint]["response_fields"]
        )

        new_fields = set(
            new_endpoints[endpoint]["response_fields"]
        )

        removed = sorted(old_fields - new_fields)
        added = sorted(new_fields - old_fields)

        for field in removed:

            findings.append({
                "type": "response_field_removed",
                "severity": "HIGH",
                "endpoint": endpoint,
                "field": field,
                "message": f"Response field '{field}' was removed."
            })

        for field in added:

            findings.append({
                "type": "response_field_added",
                "severity": "INFO",
                "endpoint": endpoint,
                "field": field,
                "message": f"Response field '{field}' was added."
            })

    return findings


def main():

    parser = argparse.ArgumentParser(
        description="ContractLens Contract Detector"
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True
    )

    snapshot_parser = subparsers.add_parser("snapshot")

    snapshot_parser.add_argument("project_path")
    snapshot_parser.add_argument("output_file")

    compare_parser = subparsers.add_parser("compare")

    compare_parser.add_argument("baseline_file")
    compare_parser.add_argument("current_file")

    args = parser.parse_args()

    if args.command == "snapshot":

        snapshot = create_snapshot(args.project_path)

        Path(args.output_file).write_text(
            json.dumps(snapshot, indent=4),
            encoding="utf-8"
        )

        print("Contract snapshot created successfully!")

    elif args.command == "compare":

        baseline = json.loads(
            Path(args.baseline_file).read_text(encoding="utf-8")
        )

        current = json.loads(
            Path(args.current_file).read_text(encoding="utf-8")
        )

        findings = compare_snapshots(baseline, current)

        print(json.dumps({
            "total_findings": len(findings),
            "findings": findings
        }, indent=4))


if __name__ == "__main__":
    main()
