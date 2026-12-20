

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

                    for member in archive.infolist():
                        target = (
                            project_path / member.filename
                        ).resolve()

                        if (
                            target != project_path.resolve()
                            and project_path.resolve() not in target.parents
                        ):
                            raise ValueError(
                                "Unsafe ZIP archive detected."
                            )

                    archive.extractall(project_path)

                python_files = list(
                    project_path.rglob("*.py")
                )

                ignored = {
                    "venv",
                    ".venv",
                    ".git",
                    "__pycache__",
                    "node_modules"
                }

                python_files = [
                    file for file in python_files
                    if not any(
                        part in ignored for part in file.parts
                    )
                ]

                if not python_files:
                    st.error("No Python files found.")
                    st.stop()

                project_roots = {
                    file.parent for file in python_files
                }

                root = min(
                    project_roots,
                    key=lambda path: len(path.parts)
                )

                st.success(
                    "Project extracted successfully!"
                )

                # Python code scanning
                scan_results = scan_project(root)

                # Dependency analysis
                graph = build_dependency_graph(root)
                dependency_results = generate_report(graph)

                # Contract analysis
                current_snapshot = create_snapshot(root)

                findings = []

                if baseline_file is not None:
                    baseline = json.load(baseline_file)

                    findings = compare_snapshots(
                        baseline,
                        current_snapshot
                    )

                # Dependency intelligence
                dependency_counts = {
                    node: graph.out_degree(node)
                    for node in graph.nodes
                }

                most_dependent = sorted(
                    dependency_counts.items(),
                    key=lambda item: item[1],
                    reverse=True
                )

                isolated_modules = [
                    node for node in graph.nodes
                    if graph.degree(node) == 0
                ]

                report = {
                    "scan": scan_results,

                    "dependencies": dependency_results,

                    "dependency_graph": {
                        "nodes": list(graph.nodes),
                        "edges": list(graph.edges)
                    },

                    "dependency_intelligence": {
                        "most_dependent": most_dependent,
                        "isolated_modules": isolated_modules,
                        "total_modules": graph.number_of_nodes(),
                        "total_dependencies": graph.number_of_edges()
                    },

                    "contract_snapshot": current_snapshot,
                    "findings": findings
                }

                st.session_state["report"] = report

            except (
                zipfile.BadZipFile,
                ValueError,
                json.JSONDecodeError
            ) as error:

                st.error(
                    f"Project upload error: {error}"
                )

            except Exception as error:

                st.error(
                    f"Analysis failed: {error}"
                )


# Display results
if "report" in st.session_state:

    report = st.session_state["report"]

    scan = report["scan"]
    dependencies = report["dependencies"]
    findings = report["findings"]

    intelligence = report["dependency_intelligence"]
    graph_data = report["dependency_graph"]

    nodes = graph_data["nodes"]
    edges = graph_data["edges"]

    st.divider()
    st.header("📊 Analysis Results")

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
        intelligence["total_dependencies"]
    )
    col4.metric("High Risk Findings", high_risk)

    st.divider()

    # Contract findings
    st.subheader("🚨 Contract Breakage Findings")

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

        st.info(
            "No comparison findings available. "
            "Upload a baseline snapshot to check for breaking changes."
        )

    st.divider()

    # Dependency intelligence
    st.subheader("🧠 Dependency Intelligence")

    col1, col2 = st.columns(2)

    col1.metric(
        "Total Modules",
        intelligence["total_modules"]
    )

    col2.metric(
        "Isolated Modules",
        len(intelligence["isolated_modules"])
    )

    st.markdown("#### Modules with the Most Dependencies")

    if intelligence["most_dependent"]:

        dependency_table = [
            {
                "Module": module,
                "Dependencies": count
            }
            for module, count in intelligence["most_dependent"]
        ]

        st.dataframe(
            dependency_table,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("No dependency relationships found.")

    st.markdown("#### Isolated Modules")

    if intelligence["isolated_modules"]:

        for module in intelligence["isolated_modules"]:
            st.write(f"• {module}")

    else:
        st.success("No isolated modules found.")

    st.divider()

    # Interactive dependency explorer
    st.subheader("🔎 Interactive Dependency Explorer")

    if nodes:

        selected_module = st.selectbox(
            "Select a Python module",
            options=sorted(nodes),
            key="selected_module"
        )

        outgoing = sorted([
            target
            for source, target in edges
            if source == selected_module
        ])

        incoming = sorted([
            source
            for source, target in edges
            if target == selected_module
        ])

        outgoing_count = len(outgoing)
        incoming_count = len(incoming)

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Depends On",
            outgoing_count
        )

        col2.metric(
            "Used By",
            incoming_count
        )

        col3.metric(
            "Total Connections",
            outgoing_count + incoming_count
        )

        st.markdown("#### Modules this module depends on")

        if outgoing:

            for module in outgoing:
                st.write(f"➡️ {module}")

        else:
            st.info("This module has no outgoing dependencies.")

        st.markdown("#### Modules that depend on this module")

        if incoming:

            for module in incoming:
                st.write(f"⬅️ {module}")

        else:
            st.info("No other modules depend on this module.")

        st.markdown("#### Dependency Attention")

        if outgoing_count >= 5:
            st.warning(
                "High dependency concentration: "
                "this module depends on many other modules. "
                "Review its coupling and change impact."
            )

        elif outgoing_count >= 3:
            st.info(
                "Moderate dependency concentration. "
                "Consider reviewing module responsibilities."
            )

        else:
            st.success(
                "Low dependency concentration based on "
                "the current outgoing dependency count."
            )

        st.caption(
            "These indicators are based on dependency counts, "
            "not security vulnerabilities or confirmed defects."
        )

    else:
        st.info("No modules available to explore.")

    st.divider()

    # Dependency report
    st.subheader("📦 Dependency Report")

    st.json(dependencies)

    # Dependency graph
    st.subheader("🕸️ Dependency Graph")

    if nodes:

        dot_lines = [
            "digraph ContractLens {",
            'rankdir="LR";',
            'node [shape=box, style="rounded,filled", fillcolor="#E8F0FE"];'
        ]

        for node in nodes:

            safe_node = (
                node.replace("\\", "\\\\")
                .replace('"', '\\"')
            )

            dot_lines.append(
                f'"{safe_node}";'
            )

        for source, target in edges:

            safe_source = (
                source.replace("\\", "\\\\")
                .replace('"', '\\"')
            )

            safe_target = (
                target.replace("\\", "\\\\")
                .replace('"', '\\"')
            )

            dot_lines.append(
                f'"{safe_source}" -> "{safe_target}";'
            )

        dot_lines.append("}")

        st.graphviz_chart(
            "\n".join(dot_lines)
        )

    else:
        st.info("No modules to visualize.")

    st.divider()

    # Downloads
    st.subheader("📄 Complete Analysis Report")

    st.download_button(
        label="Download Analysis Report",
        data=json.dumps(report, indent=4),
        file_name="contractlens_report.json",
        mime="application/json"
    )

    st.subheader("📋 Current Contract Snapshot")

    st.download_button(
        label="Download Contract Snapshot",
        data=json.dumps(
            report["contract_snapshot"],
            indent=4
        ),
        file_name="contract_snapshot.json",
        mime="application/json"
    )

