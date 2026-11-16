"""CareerCast review UI (Streamlit):  streamlit run milestone3/streamlit_app.py

Career probability visualisation, side-by-side skill gap report and report export (CSV + PDF).
Uses the same models and logic as the web app and the REST API.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from milestone2.market import CITIES, DEFAULT_CITY
from milestone2.ranking import rank_careers
from milestone3 import registry, reports, skillgap
from milestone3.roles import ROLE_NAMES

st.set_page_config(page_title="CareerCast Review UI", page_icon="🧭", layout="wide")
st.title("🧭 CareerCast: Career Review UI")
st.caption("Probability charts, skill gap analysis and report export. Scores are ranking aids, not guarantees.")

with st.sidebar:
    st.header("Your profile")
    raw = st.text_area("Skills (comma separated)", "Python, SQL, Pandas, Statistics, Machine Learning", height=110)
    certs = st.text_input("Certifications (optional)")
    city = st.selectbox("City", list(CITIES), index=list(CITIES).index(DEFAULT_CITY) if DEFAULT_CITY in CITIES else 0)
    experience = st.slider("Years of experience", 0.0, 15.0, 1.0, 0.5)
    k = st.slider("Top-K careers", 3, 15, 5)
    name = st.text_input("Your name (for the PDF)", "CareerCast user")

skills = [s.strip() for s in raw.replace("\n", ",").split(",") if s.strip()]
if not skills:
    st.info("Enter at least one skill in the sidebar.")
    st.stop()


@st.cache_data(show_spinner="Ranking careers...")
def rank(skills_t, certs, city, experience, k):
    rows, members = rank_careers(list(skills_t), certs, city, experience, None, None, k, "")
    return rows, members


rows, members = rank(tuple(skills), certs, city, experience, k)
tab1, tab2, tab3, tab4 = st.tabs(["Career probabilities", "Skill gap report", "Compare careers", "Model registry"])

with tab1:
    df = pd.DataFrame(rows)
    st.subheader(f"Top-{k} career recommendations")
    fig = px.bar(df.sort_values("composite"), x="composite", y="career", orientation="h", color="alignment", color_continuous_scale="Purples",
                 labels={"composite": "Composite score", "career": "", "alignment": "Skill alignment %"}, text="composite")
    fig.update_layout(height=max(320, 60 * len(df)), margin=dict(l=0, r=0, t=10, b=0))
    st.plotly_chart(fig, use_container_width=True)
    c1, c2 = st.columns(2)
    c1.dataframe(df[["rank", "career", "composite", "confidence", "alignment", "demand", "salary_lpa"]], hide_index=True, use_container_width=True)
    conf = go.Figure(go.Bar(x=df["career"], y=df["confidence"], error_y=dict(type="data", symmetric=False, array=df["range_high"] - df["confidence"], arrayminus=df["confidence"] - df["range_low"])))
    conf.update_layout(title="Model confidence % (bars show min-max agreement across models)", height=330, margin=dict(l=0, r=0, t=40, b=0))
    c2.plotly_chart(conf, use_container_width=True)
    st.caption(f"Models used: {', '.join(members) or 'none (ranking on alignment and market only)'}.")
    if "saved" not in st.session_state:
        st.session_state.saved = []
    pick = st.selectbox("Save a career to your shortlist", [r["career"] for r in rows])
    if st.button("Accept and save"):
        if pick not in st.session_state.saved:
            st.session_state.saved.append(pick)
    if st.session_state.get("saved"):
        st.success("Shortlist: " + ", ".join(st.session_state.saved))
    st.download_button("Download recommendations (CSV)", df.drop(columns=["member_scores"], errors="ignore").to_csv(index=False).encode("utf-8-sig"), "careercast_recommendations.csv", "text/csv")
    try:
        st.download_button("Download recommendations (PDF)", reports.recommendations_pdf(rows, name), "careercast_recommendations.pdf", "application/pdf")
    except ImportError:
        st.caption("Install reportlab for PDF export.")

with tab2:
    role = st.selectbox("Target role", ROLE_NAMES, index=ROLE_NAMES.index(rows[0]["career"]) if rows[0]["career"] in ROLE_NAMES else 0)
    report = skillgap.analyze(skills, role)
    m1, m2, m3 = st.columns(3)
    m1.metric("Skill alignment", f"{report['alignment']:.0f}%")
    m2.metric("Missing skills", len(report["missing"]))
    m3.metric("Estimated study time", f"{report['estimated_hours']} h")
    st.progress(min(1.0, report["alignment"] / 100))
    st.write(report["readiness"])
    a, b = st.columns(2)
    a.markdown("**✅ You have**\n\n" + (", ".join(report["matched"]) or "nothing from this checklist yet"))
    b.markdown("**❌ Missing**\n\n" + (", ".join(report["missing"]) or "nothing, well done"))
    for g in report["gaps"]:
        with st.expander(f"{g['skill']} · {g['priority']} priority · about {g['estimated_hours']} h"):
            st.write(g["why"])
            st.write("**Practice:** " + g["action"])
            for c in g["courses"]:
                st.markdown(f"- [{c['title']}]({c['url']}) ({c['provider']}, {c['hours']} h, {c['cost']})")
    st.download_button("Export skill gap (CSV)", reports.gap_csv(report).encode("utf-8"), "careercast_skill_gap.csv", "text/csv")
    try:
        st.download_button("Export skill gap (PDF)", reports.gap_pdf(report, name), "careercast_skill_gap.pdf", "application/pdf")
    except ImportError:
        st.caption("Install reportlab for PDF export.")

with tab3:
    left, right = st.columns(2)
    r1 = left.selectbox("Career A", ROLE_NAMES, index=0)
    r2 = right.selectbox("Career B", ROLE_NAMES, index=min(3, len(ROLE_NAMES) - 1))
    ga, gb = skillgap.analyze(skills, r1), skillgap.analyze(skills, r2)
    cmp = pd.DataFrame({"Career": [r1, r2], "Alignment %": [ga["alignment"], gb["alignment"]], "Missing skills": [len(ga["missing"]), len(gb["missing"])],
                        "Study hours": [ga["estimated_hours"], gb["estimated_hours"]]})
    st.dataframe(cmp, hide_index=True, use_container_width=True)
    axes = sorted(set(ga["required"]) | set(gb["required"]))
    have = {s.casefold() for s in skills}
    radar = go.Figure()
    for label, rep in ((r1, ga), (r2, gb)):
        radar.add_trace(go.Scatterpolar(r=[1 if (s in rep["required"] and s.casefold() in have) else 0.5 if s in rep["required"] else 0 for s in axes], theta=axes, fill="toself", name=label))
    radar.update_layout(polar=dict(radialaxis=dict(visible=False, range=[0, 1])), height=480, title="Required skills: have (outer) / missing (middle) / not required (centre)")
    st.plotly_chart(radar, use_container_width=True)

with tab4:
    reg = registry.read_registry()
    gate = registry.gate_status()
    (st.success if gate["passed"] else st.error)(gate["message"])
    if reg:
        st.dataframe(pd.DataFrame(reg["versions"])[["version", "display_name", "status", "macro_f1", "top5_recall", "trained_at"]].sort_values("version", ascending=False), hide_index=True, use_container_width=True)
    else:
        st.info("Run `python -m milestone3.registry` to register the trained models.")
