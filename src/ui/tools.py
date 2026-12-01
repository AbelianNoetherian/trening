"""Data provenance, backups, diagnostics and local record management."""

import json

import streamlit as st

import journal
import report
import schema


def render(tables, ctx, *, writable):
    st.subheader("Data sources")
    st.dataframe([
        {"Table": name, "Rows": len(frame), "Source": frame.attrs.get("source", "unknown"),
         "Fetched (UTC)": frame.attrs.get("fetched_at", "--"), "Local overrides": frame.attrs.get("local_rows", 0)}
        for name, frame in tables.items()
    ], hide_index=True, width="stretch")
    warnings = [f"{name}: {frame.attrs['load_warning']}" for name, frame in tables.items() if frame.attrs.get("load_warning")]
    for warning in warnings:
        st.warning(warning)
    st.subheader("Data quality")
    issues = ctx["data_issues"]
    unknown = ctx["unknown_exercises"]
    if not issues and not any(unknown.values()):
        st.success("No data-quality issues detected.")
    for issue in issues:
        st.warning(issue)
    for name, exercises in unknown.items():
        if exercises:
            st.warning(f"Unknown exercises in {name}: {', '.join(exercises)}. Add them to the exercise lookup or correct the spelling.")
    st.caption("Duplicates remain in the source; analysis uses the last matching entry, preferring a completed session over a stub.")
    st.subheader("Export and backup")
    st.download_button("Download report", report.generate_report(ctx), "training-report.md", "text/markdown")
    if writable:
        st.download_button("Download local journal backup", journal.backup(), "training-journal.json", "application/json")
        with st.expander("Add an exercise to the local lookup"):
            with st.form("add_exercise"):
                name = st.text_input("Canonical exercise code", help="Use the same code in your sets and reps.")
                category = st.selectbox("Category", ["strength", "sprint", "jump", "drill", "other"])
                replace = st.checkbox("Replace an existing exercise")
                save = st.form_submit_button("Save exercise")
            if save:
                try:
                    journal.save_batch(
                        {"exercises": [{"canonical_name": name, "category": category}]},
                        source=tables, replace=replace,
                    )
                except (ValueError, OSError) as exc:
                    st.error(str(exc))
                else:
                    st.rerun()
        uploaded = st.file_uploader("Restore local journal backup", type=["json"])
        if uploaded is not None:
            st.warning("Restore merges records and settings into this server's journal. Existing matching records are replaced.")
            if st.button("Restore backup", type="primary"):
                try:
                    payload = json.loads(uploaded.getvalue())
                    journal.restore(payload)
                except (ValueError, OSError, json.JSONDecodeError) as exc:
                    st.error(str(exc))
                else:
                    st.success("Local backup restored.")
                    st.rerun()
        local = journal.read_tables()
        available = [name for name, df in local.items() if not df.empty]
        if available:
            st.subheader("Manage local overrides")
            name = st.selectbox("Local table", available)
            frame = local[name]
            st.dataframe(frame, hide_index=True, width="stretch")
            records = frame.to_dict("records")
            index = st.selectbox(
                "Entry to remove", range(len(records)),
                format_func=lambda i: " / ".join(str(records[i].get(k, "")) for k in schema.KEYS[name]),
            )
            st.caption("Deleting a local override reveals any matching Sheet row. Deleting a local session also deletes its local workout details.")
            confirm = st.checkbox("Confirm deletion of this local entry")
            if st.button("Delete local entry", disabled=not confirm):
                try:
                    journal.delete_record(name, journal.record_key(name, records[index]))
                except (ValueError, OSError) as exc:
                    st.error(str(exc))
                else:
                    st.rerun()
