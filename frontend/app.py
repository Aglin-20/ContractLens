
import streamlit as st
import json
import tempfile
import zipfile
from pathlib import Path

from analyzer.scanner import scan_project
from analyzer.dependency_mapper import (
    build_dependency_graph,
    generate_report
)
from analyzer.contract_detector import (
    create_snapshot,
    compare_snapshots
)

st.set_page_config(
    page_title="ContractLens",
    page_icon="🔍",
    layout="wide"
)

st.title("🔍 ContractLens")
st.subheader("Cross-Layer Software Contract Analysis")

st.write(
    "Detect potential software contract breakages "
    "before they become production problems."
)

st.divider()

uploaded_file = st.file_uploader(
    "Upload your Python project as a ZIP file",
    type=["zip"]
)

baseline_file = st.file_uploader(
    "Upload your original API contract snapshot (optional)",
    type=["json"]
)

if uploaded_file:

    if st.button("Analyze Project", type="primary"):

        with tempfile.TemporaryDirectory() as temp_dir:

            project_path = Path(temp_dir)

            try:
                with zipfile.ZipFile(uploaded_file) as archive:

                    # Prevent files from escaping the temporary folder.
                    for member in archive.infolist():
                        target = (project_path / member.filename).resolve()

                        if (
                            target != project_path.resolve()
                            and project_path.resolve() not in target.parents
                        ):
                            raise ValueError(
                                "Unsafe ZIP archive detected."
                            )

                    archive.extractall(project_path)

                # Find the project root.
                python_files = list(project_path.rglob("*.py"))

                if not python_files:
                    st.error("No Python files found.")
                    st.stop()

                ignored = {
                    "venv", ".venv", ".git",
                    "__pycache__", "node_modules"
                }

                project_roots = {
                    file.parent
                    for file in python_files
                    if not any(
                        part in ignored for part in file.parts
                    )
                }

                if not project_roots:
                    st.error("No valid Python project found.")
                    st.stop()

                root = min(
                    project_roots,
                    key=lambda path: len(path.parts)
                )

                st.success("Project extracted successfully!")

                # Run the scanner.
                scan_results = scan_project(root)

                # Run dependency analysis.
                graph = build_dependency_graph(root)
                dependency_results = generate_report(graph)

                # Run contract extraction.
                current_snapshot = create_snapshot(root)

                findings = []

                if baseline_file is not None:

                    baseline = json.load(baseline_file)

                    findings = compare_snapshots(
                        baseline,
                        current_snapshot
                    )

                
                # Store results.
                report = {
                    "scan": scan_results,
                    "dependencies": dependency_results,
                    "dependency_graph": {
                        "nodes": list(graph.nodes),
                        "edges": list(graph.edges)
                    },
                    "contract_snapshot": current_snapshot,
                    "findings": findings
                }

                st.session_state["report"] = report

            except (zipfile.BadZipFile, ValueError) as error:
                st.error(f"Project upload error: {error}")

            except Exception as error:
                st.error(f"Analysis failed: {error}")

if "report" in st.session_state:

    report = st.session_state["report"]

    st.divider()
    st.header("Analysis Results")

    scan = report["scan"]
    dependencies = report["dependencies"]
    findings = report["findings"]

    successful = sum(
        item["status"] == "success"
        for item in scan
    )

    high_risk = sum(
        item["severity"] == "HIGH"
        for item in findings
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Python Files", len(scan))
    col2.metric("Successfully Scanned", successful)
    col3.metric(
        "Dependencies",
        dependencies["total_dependencies"]
    )
    col4.metric("High Risk Findings", high_risk)

    st.subheader("Contract Breakage Findings")

    if findings:

        for finding in findings:

            if finding["severity"] == "HIGH":
                st.error(finding["message"])
            elif finding["severity"] == "INFO":
                st.info(finding["message"])
            else:
                st.warning(finding["message"])

            st.json(finding)

    else:
        st.success(
            "No breaking changes detected against the supplied baseline."
        )

    st.subheader("Dependency Report")

    st.json(dependencies)
    st.subheader("Dependency Graph")

    graph_data = report["dependency_graph"]
    nodes = graph_data["nodes"]
    edges = graph_data["edges"]

    if nodes:
        dot_lines = ["digraph ContractLens {"]
        dot_lines.append('    rankdir="LR";')
        dot_lines.append(
            '    node [shape=box, style="rounded,filled", fillcolor="#E8F0FE"];'
        )

        for node in nodes:
            safe_node = node.replace("\\", "\\\\").replace('"', '\\"')
            dot_lines.append(f'    "{safe_node}";')

        for source, target in edges:
            safe_source = source.replace("\\", "\\\\").replace('"', '\\"')
            safe_target = target.replace("\\", "\\\\").replace('"', '\\"')
            dot_lines.append(f'    "{safe_source}" -> "{safe_target}";')

        dot_lines.append("}")

        st.graphviz_chart("\n".join(dot_lines))
    else:
        st.info("No Python modules found to visualize.")

    st.subheader("Complete Analysis Report")

    report_json = json.dumps(report, indent=4)

    st.download_button(
        label="Download Analysis Report",
        data=report_json,
        file_name="contractlens_report.json",
        mime="application/json"
    )

    st.subheader("Current Contract Snapshot")

    st.download_button(
        label="Download Contract Snapshot",
        data=json.dumps(
            report["contract_snapshot"],
            indent=4
        ),
        file_name="contract_snapshot.json",
        mime="application/json"
    )