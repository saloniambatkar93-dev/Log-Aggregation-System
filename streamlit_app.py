import streamlit as st
import pandas as pd
import plotly.express as px
import json
from pathlib import Path

st.set_page_config(
    page_title="Log Aggregation System",
    page_icon="📊",
    layout="wide"
)

st.title("📊 Log Aggregation System")
st.markdown("### Centralized Log Monitoring and Analytics Dashboard")

st.divider()

# Load available log files
log_folder = Path("sample_logs")
records = []

if log_folder.exists():
    for file in log_folder.rglob("*.jsonl"):
        with open(file, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

    for file in log_folder.rglob("*.csv"):
        try:
            records.extend(
                pd.read_csv(file).to_dict(orient="records")
            )
        except Exception:
            pass

if not records:
    st.warning("No readable sample log records found.")
    st.info("Check the sample_logs folder for JSONL or CSV files.")
    st.stop()

df = pd.DataFrame(records)

# Normalize available fields
for col, default in {
    "level": "UNKNOWN",
    "service": "Unknown",
    "message": "",
    "timestamp": None,
    "host": "Unknown"
}.items():
    if col not in df.columns:
        df[col] = default

df["level"] = df["level"].fillna("UNKNOWN").astype(str).str.upper()
df["service"] = df["service"].fillna("Unknown").astype(str)
df["message"] = df["message"].fillna("").astype(str)

# Sidebar
st.sidebar.title("Navigation")
page = st.sidebar.radio(
    "Select Section",
    ["Overview", "Log Explorer", "Services", "Alerts", "Analytics"]
)

# Metrics
total = len(df)
errors = df["level"].isin(["ERROR", "CRITICAL"]).sum()
warnings = (df["level"] == "WARNING").sum()
services = df["service"].nunique()

if page == "Overview":
    st.subheader("System Overview")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Logs", total)
    c2.metric("Errors", int(errors))
    c3.metric("Warnings", int(warnings))
    c4.metric("Services", services)

    left, right = st.columns(2)

    with left:
        counts = df["level"].value_counts().reset_index()
        counts.columns = ["Level", "Count"]
        st.plotly_chart(
            px.pie(counts, names="Level", values="Count",
                   title="Logs by Severity", hole=0.4),
            use_container_width=True
        )

    with right:
        counts = df["service"].value_counts().reset_index()
        counts.columns = ["Service", "Count"]
        st.plotly_chart(
            px.bar(counts, x="Service", y="Count",
                   title="Logs by Service"),
            use_container_width=True
        )

    st.subheader("Recent Logs")
    st.dataframe(df.head(15), use_container_width=True)

elif page == "Log Explorer":
    st.subheader("🔍 Log Explorer")

    selected = st.multiselect(
        "Filter by Severity",
        sorted(df["level"].unique()),
        default=sorted(df["level"].unique())
    )

    search = st.text_input("Search log messages")

    filtered = df[df["level"].isin(selected)]

    if search:
        filtered = filtered[
            filtered["message"].str.contains(
                search, case=False, na=False
            )
        ]

    st.write(f"Matching records: {len(filtered)}")
    st.dataframe(filtered, use_container_width=True)

    st.download_button(
        "Download Logs CSV",
        filtered.to_csv(index=False),
        "logs.csv",
        "text/csv"
    )

elif page == "Services":
    st.subheader("🖥️ Service Monitoring")

    summary = df.groupby("service").agg(
        Total_Logs=("level", "count"),
        Errors=("level", lambda x: x.isin(["ERROR", "CRITICAL"]).sum())
    ).reset_index()

    st.dataframe(summary, use_container_width=True)

elif page == "Alerts":
    st.subheader("🚨 Alert Management")

    alerts = df[df["level"].isin(
        ["ERROR", "CRITICAL", "WARNING"]
    )]

    st.metric("Alert Events", len(alerts))
    st.dataframe(alerts, use_container_width=True)

elif page == "Analytics":
    st.subheader("📈 Log Analytics")

    counts = df["level"].value_counts().reset_index()
    counts.columns = ["Level", "Count"]

    st.plotly_chart(
        px.bar(counts, x="Level", y="Count",
               title="Severity Distribution"),
        use_container_width=True
    )

    service_counts = df["service"].value_counts().reset_index()
    service_counts.columns = ["Service", "Count"]

    st.plotly_chart(
        px.bar(service_counts, x="Service", y="Count",
               title="Service Log Distribution"),
        use_container_width=True
    )

st.divider()
st.caption("Log Aggregation System | Streamlit Dashboard")
