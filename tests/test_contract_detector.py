
import pytest

from analyzer.contract_detector import (
    get_name,
    extract_models,
    extract_endpoints,
    create_snapshot,
    compare_snapshots
)

import ast

def test_get_name():
    node = ast.parse("student", mode="eval").body

    assert get_name(node) == "student"

def test_extract_models():
    code = """
from pydantic import BaseModel

class Student(BaseModel):
    name: str
    age: int
"""

    tree = ast.parse(code)
    models = extract_models(tree)

    assert "Student" in models
    assert models["Student"] == ["age", "name"]

def test_extract_endpoints():
    code = """
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class Student(BaseModel):
    name: str
    age: int

@app.get("/students", response_model=Student)
def get_students():
    pass
"""

    tree = ast.parse(code)

    models = extract_models(tree)
    endpoints = extract_endpoints(tree, models)

    assert "GET /students" in endpoints
    assert endpoints["GET /students"]["response_model"] == "Student"
    assert endpoints["GET /students"]["response_fields"] == ["age", "name"]

def test_create_snapshot(tmp_path):
    code = """
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class Student(BaseModel):
    name: str

@app.get("/students", response_model=Student)
def get_students():
    pass
"""

    (tmp_path / "main.py").write_text(code)

    snapshot = create_snapshot(tmp_path)

    assert snapshot["project"] == tmp_path.name
    assert "Student" in snapshot["models"]
    assert "GET /students" in snapshot["endpoints"]

def test_detect_removed_endpoint():
    baseline = {
        "endpoints": {
            "GET /students": {
                "response_fields": ["name"]
            }
        }
    }

    current = {
        "endpoints": {}
    }

    findings = compare_snapshots(baseline, current)

    assert len(findings) == 1
    assert findings[0]["type"] == "endpoint_removed"
    assert findings[0]["severity"] == "HIGH"

def test_detect_removed_response_field():
    baseline = {
        "endpoints": {
            "GET /students": {
                "response_fields": ["name", "age"]
            }
        }
    }

    current = {
        "endpoints": {
            "GET /students": {
                "response_fields": ["name"]
            }
        }
    }

    findings = compare_snapshots(baseline, current)

    assert len(findings) == 1
    assert findings[0]["type"] == "response_field_removed"
    assert findings[0]["field"] == "age"

def test_detect_added_response_field():
    baseline = {
        "endpoints": {
            "GET /students": {
                "response_fields": ["name"]
            }
        }
    }

    current = {
        "endpoints": {
            "GET /students": {
                "response_fields": ["name", "age"]
            }
        }
    }

    findings = compare_snapshots(baseline, current)

    assert len(findings) == 1
    assert findings[0]["type"] == "response_field_added"
    assert findings[0]["field"] == "age"

def test_no_changes():
    snapshot = {
        "endpoints": {
            "GET /students": {
                "response_fields": ["name", "age"]
            }
        }
    }

    findings = compare_snapshots(snapshot, snapshot)

    assert findings == []

def test_invalid_project_path(tmp_path):
    invalid_path = tmp_path / "missing"

    with pytest.raises(ValueError):
        create_snapshot(invalid_path)