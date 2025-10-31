#!/usr/bin/env python3
"""
Streamlit app for visualizing Claude trace collection results.
Run with: streamlit run visualize_traces.py
"""

import streamlit as st
import json
import pandas as pd
from pathlib import Path
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(
    page_title="FrontierCO Trace Visualizer", page_icon="🔍", layout="wide"
)


@st.cache_data
def load_traces(traces_dir: str):
    """Load all trace files from the directory."""
    traces_path = Path(traces_dir)

    if not traces_path.exists():
        return None, None

    # Load summary if available
    summary_file = traces_path / "collection_summary.json"
    summary = None
    if summary_file.exists():
        with open(summary_file) as f:
            summary = json.load(f)

    # Load individual traces
    traces = []
    for trace_file in traces_path.glob("*_trace.json"):
        try:
            with open(trace_file) as f:
                trace = json.load(f)
                trace["filename"] = trace_file.name
                traces.append(trace)
        except Exception as e:
            st.warning(f"Failed to load {trace_file.name}: {e}")

    return summary, traces


def create_overview_metrics(summary, traces):
    """Display overview metrics."""
    st.header("📊 Collection Overview")

    if summary:
        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.metric("Total Instances", summary.get("total_instances", 0))
        with col2:
            st.metric(
                "Successful Generations",
                f"{summary.get('successful_generations', 0)}/{summary.get('total_instances', 0)}",
            )
        with col3:
            st.metric(
                "Successful Evaluations",
                f"{summary.get('successful_evaluations', 0)}/{summary.get('total_instances', 0)}",
            )
        with col4:
            st.metric("Estimated Cost", f"${summary.get('estimated_cost_usd', 0):.2f}")

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Input Tokens", f"{summary.get('total_input_tokens', 0):,}")
        with col2:
            st.metric(
                "Total Output Tokens", f"{summary.get('total_output_tokens', 0):,}"
            )
        with col3:
            st.metric("Total Tokens", f"{summary.get('total_tokens', 0):,}")


def create_problem_breakdown(traces):
    """Show breakdown by problem type."""
    st.header("🎯 Problem Type Breakdown")

    # Group traces by problem
    problem_stats = {}
    for trace in traces:
        problem = trace.get("problem", "Unknown")
        if problem not in problem_stats:
            problem_stats[problem] = {
                "total": 0,
                "successful_gen": 0,
                "successful_eval": 0,
                "failed_eval": 0,
                "avg_score": [],
                "total_tokens": 0,
            }

        stats = problem_stats[problem]
        stats["total"] += 1

        if trace.get("response", {}).get("success"):
            stats["successful_gen"] += 1

        if trace.get("evaluation"):
            if trace["evaluation"].get("success"):
                stats["successful_eval"] += 1
                score = trace["evaluation"].get("score")
                if isinstance(score, (int, float)):
                    stats["avg_score"].append(score)
            else:
                stats["failed_eval"] += 1

        stats["total_tokens"] += trace.get("response", {}).get("total_tokens", 0)

    # Create DataFrame
    df_data = []
    for problem, stats in problem_stats.items():
        avg_score = (
            sum(stats["avg_score"]) / len(stats["avg_score"])
            if stats["avg_score"]
            else None
        )
        df_data.append(
            {
                "Problem": problem,
                "Total": stats["total"],
                "Gen Success": stats["successful_gen"],
                "Eval Success": stats["successful_eval"],
                "Eval Failed": stats["failed_eval"],
                "Avg Score": f"{avg_score:.2f}" if avg_score else "N/A",
                "Total Tokens": f"{stats['total_tokens']:,}",
            }
        )

    df = pd.DataFrame(df_data)
    st.dataframe(df, use_container_width=True)

    # Visualizations
    col1, col2 = st.columns(2)

    with col1:
        # Success rate chart
        fig = go.Figure(
            data=[
                go.Bar(name="Gen Success", x=df["Problem"], y=df["Gen Success"]),
                go.Bar(name="Eval Success", x=df["Problem"], y=df["Eval Success"]),
                go.Bar(name="Eval Failed", x=df["Problem"], y=df["Eval Failed"]),
            ]
        )
        fig.update_layout(
            title="Success/Failure by Problem Type",
            barmode="group",
            xaxis_title="Problem",
            yaxis_title="Count",
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        # Token usage chart
        token_data = pd.DataFrame(df_data)
        token_data["Total Tokens (numeric)"] = (
            token_data["Total Tokens"].str.replace(",", "").astype(int)
        )
        fig = px.bar(
            token_data,
            x="Problem",
            y="Total Tokens (numeric)",
            title="Token Usage by Problem Type",
        )
        fig.update_layout(yaxis_title="Total Tokens")
        st.plotly_chart(fig, use_container_width=True)


def display_trace_details(trace):
    """Display detailed view of a single trace."""
    st.subheader(f"Instance: {trace.get('instance', 'Unknown')}")

    # Metadata
    col1, col2, col3 = st.columns(3)
    with col1:
        st.write(f"**Problem:** {trace.get('problem', 'Unknown')}")
    with col2:
        response = trace.get("response", {})
        st.write(f"**Tokens:** {response.get('total_tokens', 0):,}")
    with col3:
        timestamp = trace.get("timestamp", "Unknown")
        st.write(
            f"**Time:** {timestamp.split('T')[1][:8] if 'T' in timestamp else timestamp}"
        )

    # Response details
    response = trace.get("response", {})

    # Show thinking if present
    if response.get("thinking"):
        with st.expander("🧠 Extended Thinking", expanded=False):
            st.text_area(
                "Thinking Process",
                response["thinking"],
                height=200,
                key=f"thinking_{trace['filename']}",
            )

    # Show generated code
    if response.get("code"):
        with st.expander("💻 Generated Code", expanded=True):
            st.code(response["code"], language="python")
    elif response.get("error"):
        st.error(f"Generation Error: {response['error']}")

    # Show evaluation results
    evaluation = trace.get("evaluation")
    if evaluation:
        with st.expander("📈 Evaluation Results", expanded=True):
            if evaluation.get("success"):
                score = evaluation.get("score")
                st.success(
                    f"**Score:** {score:.4f}"
                    if isinstance(score, float)
                    else f"**Score:** {score}"
                )
            else:
                st.error(
                    f"**Evaluation Failed:** {evaluation.get('error', 'Unknown error')}"
                )
    else:
        st.warning("No evaluation results available")

    # Show prompt (collapsed by default)
    if trace.get("prompt"):
        with st.expander("📝 Prompt", expanded=False):
            st.text_area(
                "Full Prompt",
                trace["prompt"],
                height=300,
                key=f"prompt_{trace['filename']}",
            )


def main():
    st.title("🔍 FrontierCO Trace Visualizer")
    st.markdown("Explore and analyze Claude trace collection results")

    # Sidebar for configuration
    with st.sidebar:
        st.header("⚙️ Settings")
        traces_dir = st.text_input("Traces Directory", "traces")

        if st.button("🔄 Reload Data"):
            st.cache_data.clear()
            st.rerun()

    # Load data
    summary, traces = load_traces(traces_dir)

    if traces is None:
        st.error(f"❌ Traces directory '{traces_dir}' not found!")
        st.info(
            "Run the trace collection script first: `python collect_claude_traces.py`"
        )
        return

    if not traces:
        st.warning(f"⚠️ No trace files found in '{traces_dir}'")
        return

    # Overview metrics
    if summary:
        create_overview_metrics(summary, traces)
        st.divider()

    # Problem breakdown
    create_problem_breakdown(traces)
    st.divider()

    # Individual trace explorer
    st.header("🔎 Trace Explorer")

    # Filters
    col1, col2, col3 = st.columns(3)

    with col1:
        problems = sorted(set(t.get("problem", "Unknown") for t in traces))
        selected_problem = st.selectbox("Filter by Problem", ["All"] + problems)

    with col2:
        filter_success = st.selectbox(
            "Filter by Success", ["All", "Successful", "Failed"]
        )

    with col3:
        sort_by = st.selectbox("Sort by", ["Timestamp", "Score", "Tokens"])

    # Filter traces
    filtered_traces = traces
    if selected_problem != "All":
        filtered_traces = [
            t for t in filtered_traces if t.get("problem") == selected_problem
        ]

    if filter_success == "Successful":
        filtered_traces = [
            t for t in filtered_traces if t.get("response", {}).get("success")
        ]
    elif filter_success == "Failed":
        filtered_traces = [
            t for t in filtered_traces if not t.get("response", {}).get("success")
        ]

    # Sort traces
    if sort_by == "Timestamp":
        filtered_traces.sort(key=lambda t: t.get("timestamp", ""), reverse=True)
    elif sort_by == "Score":
        filtered_traces.sort(
            key=lambda t: t.get("evaluation", {}).get("score", float("-inf"))
            if isinstance(t.get("evaluation", {}).get("score"), (int, float))
            else float("-inf"),
            reverse=True,
        )
    elif sort_by == "Tokens":
        filtered_traces.sort(
            key=lambda t: t.get("response", {}).get("total_tokens", 0), reverse=True
        )

    st.write(f"Showing {len(filtered_traces)} of {len(traces)} traces")

    # Display traces
    if filtered_traces:
        # Create trace selector
        trace_options = [
            f"{t.get('problem', 'Unknown')} - {t.get('instance', 'Unknown')} "
            f"({'✓' if t.get('response', {}).get('success') else '✗'})"
            for t in filtered_traces
        ]

        selected_idx = st.selectbox(
            "Select Trace",
            range(len(filtered_traces)),
            format_func=lambda i: trace_options[i],
        )

        if selected_idx is not None:
            st.divider()
            display_trace_details(filtered_traces[selected_idx])
    else:
        st.info("No traces match the current filters")

    # Footer
    st.divider()
    st.caption(f"Loaded {len(traces)} traces from {traces_dir}")


if __name__ == "__main__":
    main()
