# app.py
import os
import streamlit as st
import pandas as pd
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
import requests
import plotly.express as px
import plotly.figure_factory as ff

# --------------------------------------------------
# 🔧 Load environment variables
# --------------------------------------------------
load_dotenv()

USER = os.getenv("user")
PASSWORD = os.getenv("password")
HOST = os.getenv("host")
PORT = os.getenv("port")
DBNAME = os.getenv("dbname")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

# --------------------------------------------------
# 🧠 Database connection
# --------------------------------------------------
@st.cache_resource(show_spinner=False)
def get_db_conn():
    try:
        conn = psycopg2.connect(
            user=USER,
            password=PASSWORD,
            host=HOST,
            port=PORT,
            dbname=DBNAME,
            sslmode="require",
            cursor_factory=RealDictCursor,
        )
        return conn
    except Exception as e:
        st.error(f"❌ Database connection failed: {e}")
        st.stop()


def run_sql(sql_text):
    conn = get_db_conn()
    with conn.cursor() as cur:
        cur.execute(sql_text)
        rows = cur.fetchall()
    return pd.DataFrame(rows)


# --------------------------------------------------
# 🤖 AI Job Description Generator
# --------------------------------------------------
def generate_job_profile(role, grade, purpose, top_candidates):
    if not OPENROUTER_API_KEY:
        return "⚠️ OPENROUTER_API_KEY missing in .env"

    names = ", ".join(top_candidates)
    prompt = f"""
    You are an HR analyst. Write a professional, well-formatted job description.

    **Role:** {role}
    **Level:** {grade}
    **Purpose:** {purpose}
    **Benchmark Employees:** {names}

    Include these sections:
    - **Job Summary**
    - **Key Responsibilities** (3–5 bullet points)
    - **Core Competencies** (4–5 bullet points)
    - **Suggested Development Focus**

    Format it cleanly with Markdown-style headers and bullet points.
    """

    try:
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        }
        data = {
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": "You are an expert HR consultant and writer."},
                {"role": "user", "content": prompt},
            ],
        }
        r = requests.post(url, headers=headers, json=data, timeout=30)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]
    except Exception as e:
        return f"⚠️ OpenRouter error: {e}"


# --------------------------------------------------
# 🖥️ Streamlit App Setup
# --------------------------------------------------
st.set_page_config(page_title="Talent Match Intelligence", layout="wide")
st.title("🎯 Talent Match Intelligence Dashboard")

# ----------------------------------------------
# STEP 0: Load Data
# ----------------------------------------------
@st.cache_data(show_spinner=False)
def load_data():
    df = run_sql("""
    with tv as (
    select 
    de.*, dc.name as company_name, da.name as area_name, dp.name as position_name,
    dd.name as department_name, ddi.name as division_name, ddir.name as directorate_name,
    dg.name as grade_name, ded.name as education_name, dm.name as major_name, 
    tgv. "Adaptability & Stress Tolerance",
    tgv. "Cognitive Complexity & Problem-Solving",
    tgv. "Conscientiousness & Reliability",
    tgv. "Creativity & Innovation Orientation",
    tgv. "Cultural & Values Urgency",
    tgv. "Leadership & Influence",
    tgv. "Motivation & Drive",
    tgv. "Social Orientation & Collaboration"
    from dim_employee de 
    left join dim_companies dc on de.company_id = dc.company_id
    left join dim_areas da on de.area_id = da.area_id
    left join dim_position dp on de.position_id = dp.position_id
    left join dim_department dd on de.department_id = dd.department_id
    left join dim_division ddi on de.division_id = ddi.division_id
    left join dim_directorate ddir on de.directorate_id = ddir.directorate_id
    left join dim_grade dg on dg.grade_id = de.grade_id
    left join dim_education ded on ded.education_id = de.education_id
    left join dim_major dm on dm.major_id = de.major_id
    left join tgv_data2 tgv on tgv.employee_id = de.employee_id
    ),
    tgv_full as (
    select 
    employee_id, fullname, nip, years_of_service_months/12 as year_experince, company_name, area_name, position_name, 
    department_name, division_name, directorate_name, grade_name, education_name, major_name, 
    "Adaptability & Stress Tolerance", "Cognitive Complexity & Problem-Solving", "Conscientiousness & Reliability",
    "Creativity & Innovation Orientation", "Cultural & Values Urgency", "Leadership & Influence",
    "Motivation & Drive", "Social Orientation & Collaboration",
    case 
        when position_name in ('Data Analyst', 'Finance Officer') then 'Analytical & Precision' 
        when position_name in ('HRBP', 'Sales Supervisor') then 'People & Influence'
        when position_name in ('Brand Executive', 'Supply Planner') then 'Creative & Coordination'
    end as group_position
    from tv),
    tgv_full2 as (
    select *,
    case 
        when "grade_name"='III' and "group_position"='Analytical & Precision' then 
            0.1*"Adaptability & Stress Tolerance"+0.17*"Cognitive Complexity & Problem-Solving" + 
            0.13*"Conscientiousness & Reliability"+0.07*"Creativity & Innovation Orientation"+
            0.03*(case when "Cultural & Values Urgency"=0 then 1 else "Cultural & Values Urgency" end )+
            0.06*"Leadership & Influence"+0.13*"Motivation & Drive"+0.08*"Social Orientation & Collaboration"
        else 0 
    end as final_score 
    from tgv_full)
    select * 
    from tgv_full2 
    left join performance_yearly_final scoring on tgv_full2.employee_id=scoring.employee_id;
    """)
    df["employee_id"] = df["employee_id"].astype(str)
    df = df[df["final_score"].notna() & (df["final_score"] > 0)]
    return df


df = load_data()

# ----------------------------------------------
# STEP 1: Role Selection
# ----------------------------------------------
st.sidebar.header("🔧 Step 1: Define Role")
role_list = sorted(df["position_name"].dropna().unique().tolist())
role = st.sidebar.selectbox("Choose Role Name", role_list)
level_list = sorted(df["grade_name"].dropna().unique().tolist())
grade = st.sidebar.selectbox("Choose Level / Grade", level_list)
purpose = st.sidebar.text_area("Role Purpose", "Analyze data to generate insights")

if "benchmarks" not in st.session_state:
    st.session_state.benchmarks = []
if "step" not in st.session_state:
    st.session_state.step = "select"

if st.sidebar.button("📋 Generate Benchmark Candidates"):
    st.session_state.step = "benchmark"

# ----------------------------------------------
# STEP 2: Benchmark Selection
# ----------------------------------------------
if st.session_state.step == "benchmark":
    filtered = df[(df["position_name"] == role) & (df["grade_name"] == grade)]
    if filtered.empty:
        st.warning("No employees found for this role and level.")
        st.stop()

    top_cutoff = filtered["final_score"].quantile(0.8)
    top_performers = filtered[filtered["final_score"] >= top_cutoff].copy()

    st.subheader(f"🏆 Select Benchmark Employees for {role} (Level {grade})")
    st.caption("Tick 1–3 high-performing employees to use as benchmark.")

    top_performers["Select"] = top_performers["employee_id"].isin(st.session_state.benchmarks)
    cols_to_show = [
        "Select",
        "employee_id",
        "fullname",
        "position_name",
        "department_name",
        "division_name",
        "year_experince",
        "final_score",
        "Adaptability & Stress Tolerance",
        "Cognitive Complexity & Problem-Solving",
        "Conscientiousness & Reliability",
        "Creativity & Innovation Orientation",
        "Cultural & Values Urgency",
        "Leadership & Influence",
        "Motivation & Drive",
        "Social Orientation & Collaboration",
    ]

    edited = st.data_editor(
        top_performers[cols_to_show],
        hide_index=True,
        use_container_width=True,
        key="benchmark_table",
    )

    selected_bench = edited[edited["Select"] == True]["employee_id"].tolist()
    st.session_state.benchmarks = selected_bench

    if selected_bench:
        st.success(f"✅ Selected {len(selected_bench)} benchmark employee(s).")
        if st.button("🚀 Run Full Analysis"):
            st.session_state.step = "run"


# ----------------------------------------------
# STEP 3: Run Analysis
# ----------------------------------------------
if st.session_state.step == "run" and st.session_state.benchmarks:
    selected_ids = st.session_state.benchmarks
    tgv_cols = [
        "Adaptability & Stress Tolerance",
        "Cognitive Complexity & Problem-Solving",
        "Conscientiousness & Reliability",
        "Creativity & Innovation Orientation",
        "Cultural & Values Urgency",
        "Leadership & Influence",
        "Motivation & Drive",
        "Social Orientation & Collaboration",
    ]

    baseline = df[df["employee_id"].isin(selected_ids)]["final_score"].mean()
    df["match_pct"] = (df["final_score"] / baseline) * 100
    benchmark_tgv = df[df["employee_id"].isin(selected_ids)][tgv_cols].mean()

    def calc_tgv_match(row):
        diff = abs(row[tgv_cols] - benchmark_tgv)
        relative_diff = (diff / benchmark_tgv).replace([float("inf"), -float("inf")], 0)
        match_pct = 100 - relative_diff.mean() * 100
        return max(min(match_pct, 100), 0)

    df["tgv_match_pct"] = df.apply(calc_tgv_match, axis=1)
    df = df.sort_values("match_pct", ascending=False)

    tab1, tab2, tab3, tab4 = st.tabs(
        ["🏅 Top Matches", "🔥 TGV Heatmap", "🧠 TGV Comparison", "🧩 Role Description"]
    )

    with tab1:
        st.subheader("🏅 Top Matches by Final Score and TGV Fit")
        cols = [
            "employee_id",
            "fullname",
            "position_name",
            "grade_name",
            "department_name",
            "final_score",
            "match_pct",
            "tgv_match_pct",
        ] + tgv_cols
        st.dataframe(df[cols].head(20), use_container_width=True)

    # ----------------------------------------------
    # 🔥 NEW TAB: TGV Heatmap
    # ----------------------------------------------
    with tab2:
        st.subheader("🔥 TGV Competency Heatmap (Top 20 Employees)")
        heatmap_df = df.head(20).set_index("fullname")[tgv_cols]
        fig_heat = ff.create_annotated_heatmap(
            z=heatmap_df.values,
            x=tgv_cols,
            y=heatmap_df.index.tolist(),
            colorscale="Viridis",
            showscale=True,
            annotation_text=heatmap_df.round(2).astype(str).values,
            hoverinfo="z",
        )
        fig_heat.update_layout(
            height=700,
            margin=dict(l=100, r=30, t=50, b=50),
            xaxis=dict(side="bottom"),
        )
        st.plotly_chart(fig_heat, use_container_width=True)

    # ----------------------------------------------
    # 🧠 Radar + Comparison
    # ----------------------------------------------
    with tab3:
        st.subheader("🧠 TGV Trait Comparison")
        mean_all = df[tgv_cols].mean()
        radar_df = pd.DataFrame({
            "Trait": tgv_cols,
            "Benchmark Avg": benchmark_tgv.values,
            "Overall Avg": mean_all.values,
        })

        employee_list = df["fullname"].dropna().unique().tolist()
        top_default = df.iloc[0]["fullname"] if not df.empty else "-- None --"
        selected_emp = st.selectbox(
            "Compare a specific employee to benchmark:",
            ["-- None --"] + employee_list,
            index=employee_list.index(top_default) + 1 if top_default in employee_list else 0,
        )

        if selected_emp != "-- None --":
            emp_row = df[df["fullname"] == selected_emp][tgv_cols].iloc[0]
            radar_df[selected_emp] = emp_row.values

        radar_melt = radar_df.melt(id_vars="Trait", var_name="Group", value_name="Score")
        fig_radar = px.line_polar(
            radar_melt,
            r="Score",
            theta="Trait",
            color="Group",
            line_close=True,
            title="TGV Trait Comparison",
        )
        fig_radar.update_traces(fill="toself")
        st.plotly_chart(fig_radar, use_container_width=True)

    # ----------------------------------------------
    # 🧩 AI Role Description
    # ----------------------------------------------
    with tab4:
        st.subheader("🧩 AI-Generated Role Description")
        top_names = df[df["employee_id"].isin(selected_ids)]["fullname"].tolist()
        jd = generate_job_profile(role, grade, purpose, top_names)
        st.markdown(
            f"""
            <div style="background-color:#1e1e1e;padding:20px;border-radius:10px;border:1px solid #333">
            <pre style="white-space:pre-wrap;color:#dcdcdc;font-size:15px;line-height:1.6">
            {jd}
            </pre>
            </div>
            """,
            unsafe_allow_html=True,
        )
