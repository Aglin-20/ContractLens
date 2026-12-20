
import pytest
from pathlib import Path

from analyzer.dependency_mapper import (
    get_module_name,
    extract_imports,
    build_dependency_graph,
    generate_report
)

def test_get_module_name(tmp_path):
    file = tmp_path / "helper.py"

    result = get_module_name(file, tmp_path)

    assert result == "helper"

def test_extract_imports(tmp_path):
    file = tmp_path / "sample.py"

    file.write_text(
        "import os\n"
        "import json\n"
        "from pathlib import Path\n"
    )

    result = extract_imports(file)

    assert "os" in result
    assert "json" in result
    assert "pathlib" in result

def test_build_dependency_graph(tmp_path):
    (tmp_path / "main.py").write_text(
        "import helper\n"
    )

    (tmp_path / "helper.py").write_text(
        "def greet(): pass\n"
    )

    graph = build_dependency_graph(tmp_path)

    assert "main" in graph.nodes
    assert "helper" in graph.nodes
    assert graph.has_edge("main", "helper")

def test_detect_package_dependency(tmp_path):
    package = tmp_path / "mypackage"
    package.mkdir()

    (package / "__init__.py").write_text("")
    (package / "helper.py").write_text("")

    (tmp_path / "main.py").write_text(
        "import mypackage.helper\n"
    )

    graph = build_dependency_graph(tmp_path)

    assert graph.has_edge("main", "mypackage.helper")

def test_ignore_virtual_environment(tmp_path):
    (tmp_path / "main.py").write_text("print('Hello')")

    venv = tmp_path / "venv"
    venv.mkdir()

    (venv / "ignored.py").write_text("print('Ignored')")

    graph = build_dependency_graph(tmp_path)

    assert "main" in graph.nodes
    assert "venv.ignored" not in graph.nodes

def test_generate_report(tmp_path):
    (tmp_path / "main.py").write_text("import helper")
    (tmp_path / "helper.py").write_text("print('Hello')")

    graph = build_dependency_graph(tmp_path)
    report = generate_report(graph)

    assert report["total_files"] == 2
    assert report["total_dependencies"] == 1
    assert {
        "module": "main",
        "depends_on": ["helper"]
    } in report["files"]

def test_invalid_project_path(tmp_path):
    invalid_path = tmp_path / "missing"

    with pytest.raises(ValueError):
        build_dependency_graph(invalid_path)

def test_syntax_error_file_is_ignored_for_imports(tmp_path):
    file = tmp_path / "broken.py"
    file.write_text("def hello(:\n")

    result = extract_imports(file)

    assert result == []