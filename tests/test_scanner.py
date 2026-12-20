
import pytest
from pathlib import Path

from analyzer.scanner import analyze_file, scan_project

def test_detect_function(tmp_path):
    file = tmp_path / "sample.py"
    file.write_text("def hello():\n    pass")

    result = analyze_file(file)

    assert result["status"] == "success"
    assert result["functions"][0]["name"] == "hello"

def test_detect_async_function(tmp_path):
    file = tmp_path / "sample.py"
    file.write_text("async def fetch_data():\n    pass")

    result = analyze_file(file)

    assert result["functions"][0]["name"] == "fetch_data"

def test_detect_class(tmp_path):
    file = tmp_path / "sample.py"
    file.write_text("class Student:\n    pass")

    result = analyze_file(file)

    assert result["classes"][0]["name"] == "Student"

def test_detect_imports(tmp_path):
    file = tmp_path / "sample.py"
    file.write_text(
        "import os\n"
        "from pathlib import Path\n"
    )

    result = analyze_file(file)

    assert "os" in result["imports"]
    assert "pathlib" in result["imports"]

def test_detect_function_calls(tmp_path):
    file = tmp_path / "sample.py"
    file.write_text(
        "print('Hello')\n"
        "len([1, 2, 3])"
    )

    result = analyze_file(file)

    call_names = [
        call["name"] for call in result["function_calls"]
    ]

    assert "print" in call_names
    assert "len" in call_names

def test_syntax_error(tmp_path):
    file = tmp_path / "sample.py"
    file.write_text("def hello(:\n    pass")

    result = analyze_file(file)

    assert result["status"] == "syntax_error"

def test_scan_project(tmp_path):
    (tmp_path / "first.py").write_text("def first(): pass")
    (tmp_path / "second.py").write_text("class Second: pass")

    results = scan_project(tmp_path)

    assert len(results) == 2
    assert all(item["status"] == "success" for item in results)

def test_invalid_project_path(tmp_path):
    invalid_path = tmp_path / "missing_folder"

    with pytest.raises(ValueError):
        scan_project(invalid_path)