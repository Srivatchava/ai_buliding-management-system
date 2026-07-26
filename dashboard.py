import streamlit as st
import json
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import os

# Set page config
st.set_page_config(
    page_title="Eco-Loop Building Agents Dashboard",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom premium CSS injection
st.markdown("""
<style>
    /* Dark Theme Base */
    .stApp {
        background-color: #0d0e15;
        color: #e2e8f0;
        font-family: 'Inter', sans-serif;
    }
    
    /* Header Style */
    h1, h2, h3 {
        color: #ffffff !important;
        font-weight: 700 !important;
        letter-spacing: -0.5px;
    }
    
    .main-title {
        background: linear-gradient(135deg, #6366f1, #a855f7, #ec4899);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-size: 3rem !important;
        margin-bottom: 2rem !important;
        text-align: center;
        font-weight: 800 !important;
    }
    
    /* Custom Card Style with Gradients */
    .metric-card {
        border-radius: 16px;
        padding: 1.5rem;
        margin: 0.5rem 0;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.2);
        transition: transform 0.3s ease;
        border: 1px solid rgba(255, 255, 255, 0.05);
    }
    .metric-card:hover {
        transform: translateY(-5px);
    }
    .card-baseline {
        background: linear-gradient(135deg, #1e1b4b, #311042);
    }
    .card-ai {
        background: linear-gradient(135deg, #064e3b, #022c22);
        border: 1px solid rgba(16, 185, 129, 0.2);
    }
    .card-savings {
        background: linear-gradient(135deg, #7c2d12, #451a03);
        border: 1px solid rgba(249, 115, 22, 0.2);
    }
    
    .card-title {
        font-size: 1rem;
        color: #cbd5e1;
        margin-bottom: 0.5rem;
        text-transform: uppercase;
        letter-spacing: 1px;
    }
    
    .card-value {
        font-size: 2.2rem;
        font-weight: 800;
        color: #ffffff;
    }
    .card-subtext {
        font-size: 0.9rem;
        color: #94a3b8;
        margin-top: 0.5rem;
    }
    
    /* Sidebar Styling */
    section[data-testid="stSidebar"] {
        background-color: #11131c;
        border-right: 1px solid rgba(255, 255, 255, 0.05);
    }
</style>
""", unsafe_allow_html=True)

# Load data
DATA_FILE = "dashboard_data.json"

@st.cache_data
def load_data():
    if not os.path.exists(DATA_FILE):
        return None
    with open(DATA_FILE, "r") as f:
        return json.load(f)

data = load_data()

# App Sidebar
st.sidebar.markdown("<h2 style='text-align: center; color: white;'>⚙️ Control Panel</h2>", unsafe_allow_html=True)
st.sidebar.info("This dashboard displays the comparative analysis of the **Baseline** (fixed schedule) run vs. the **AI-Controlled** (Ollama + MCP) run.")

if st.sidebar.button("🔄 Refresh Data"):
    st.cache_data.clear()
    st.rerun()

# Export to PDF Button via JS injection
st.sidebar.markdown("""
    <button onclick="window.print()" style="
        width: 100%;
        padding: 0.5rem;
        margin-top: 10px;
        background-color: #4f46e5;
        color: white;
        border: none;
        border-radius: 8px;
        cursor: pointer;
        font-weight: bold;
    ">📄 Export to PDF</button>
""", unsafe_allow_html=True)

st.markdown("<h1 class='main-title'>Eco-Loop Building Agents</h1>", unsafe_allow_html=True)
st.markdown("<h4 style='text-align: center; color: #cbd5e1; margin-top: -1.5rem;'>Closed-loop LLM Building Energy & Comfort Optimization Dashboard</h4>", unsafe_allow_html=True)
st.write("---")

if data is None:
    st.warning("⚠️ **No dashboard data found.** Please run the simulation runs and the aggregation script first:")
    st.code("""
python scripts/run_baseline.py
python scripts/run_ai_controlled.py
python scripts/build_dashboard_data.py
    """, language="bash")
    st.stop()

# Summaries
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.markdown(f"""
    <div class="metric-card card-baseline">
        <div class="card-title">📉 Baseline Energy</div>
        <div class="card-value">{data['kwh_baseline']:.2f} <span style="font-size: 1.2rem;">kWh</span></div>
        <div class="card-subtext">Static Scheduled Controls | Comfort Compliance: {data['compliance_baseline']:.1f}%</div>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown(f"""
    <div class="metric-card card-ai">
        <div class="card-title">🤖 AI-Controlled Energy</div>
        <div class="card-value">{data['kwh_ai']:.2f} <span style="font-size: 1.2rem;">kWh</span></div>
        <div class="card-subtext">Ollama Qwen2.5:3B + ReAct | Comfort Compliance: {data['compliance_ai']:.1f}%</div>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown(f"""
    <div class="metric-card card-savings">
        <div class="card-title">⚡ Energy Savings</div>
        <div class="card-value">{data['savings_pct']:.1f}% <span style="font-size: 1.2rem;">Reduction</span></div>
        <div class="card-subtext">Measured over the same simulated time horizon</div>
    </div>
    """, unsafe_allow_html=True)

with col4:
    co2_base = data.get('co2_baseline', data['kwh_baseline'] * 0.42)
    co2_ai = data.get('co2_ai', data['kwh_ai'] * 0.42)
    st.markdown(f"""
    <div class="metric-card card-savings" style="background: linear-gradient(135deg, #065f46, #047857);">
        <div class="card-title">🌱 Carbon Footprint</div>
        <div class="card-value">{co2_ai:.2f} <span style="font-size: 1.2rem;">kg CO₂</span></div>
        <div class="card-subtext">Baseline: {co2_base:.2f} kg CO₂ (0.42 kg CO₂/kWh)</div>
    </div>
    """, unsafe_allow_html=True)

st.write("")

# Convert timeseries to DataFrame
df_ts = pd.DataFrame(data["timeseries"])
df_ts["timestamp"] = df_ts.apply(lambda r: f"Jan {int(r['day']):02d} {int(r['hour']):02d}:00", axis=1)

# Tab views
tab1, tab2, tab3 = st.tabs(["📊 Performance Charts", "🧠 AI Decisions Log", "📋 Raw Data"])

with tab1:
    st.subheader("Temperature & Comfort Profiles")
    
    # Zone selector
    selected_zone = st.selectbox("Select Zone for Analysis:", df_ts["zone"].unique())
    df_zone = df_ts[df_ts["zone"] == selected_zone]
    
    # 1. Temperature Timeline Chart
    fig_temp = go.Figure()
    fig_temp.add_trace(go.Scatter(
        x=df_zone["timestamp"], y=df_zone["baseline_temp"],
        name="Baseline Temperature", line=dict(color="#6366f1", width=2)
    ))
    fig_temp.add_trace(go.Scatter(
        x=df_zone["timestamp"], y=df_zone["ai_temp"],
        name="AI-Controlled Temperature", line=dict(color="#10b981", width=2)
    ))
    fig_temp.update_layout(
        title=f"Zone Temperature Profile comparison for {selected_zone}",
        xaxis_title="Time",
        yaxis_title="Temperature (°C)",
        template="plotly_dark",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=40, r=40, t=40, b=40)
    )
    st.plotly_chart(fig_temp, use_container_width=True)
    
    # 2. PMV Comfort Timeline Chart
    fig_pmv = go.Figure()
    fig_pmv.add_trace(go.Scatter(
        x=df_zone["timestamp"], y=df_zone["baseline_pmv"],
        name="Baseline PMV", line=dict(color="#a855f7", width=2)
    ))
    fig_pmv.add_trace(go.Scatter(
        x=df_zone["timestamp"], y=df_zone["ai_pmv"],
        name="AI-Controlled PMV", line=dict(color="#f59e0b", width=2)
    ))
    
    # Add target comfort band shadings [-0.5, 0.5]
    fig_pmv.add_hrect(
        y0=-0.5, y1=0.5, line_width=0, fillcolor="rgba(16, 185, 129, 0.15)",
        annotation_text="Comfort Band [-0.5, +0.5]", annotation_position="top left"
    )
    
    fig_pmv.update_layout(
        title=f"Zone Predicted Mean Vote (PMV) Comfort index comparison for {selected_zone}",
        xaxis_title="Time",
        yaxis_title="Fanger PMV Index",
        template="plotly_dark",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=40, r=40, t=40, b=40)
    )
    st.plotly_chart(fig_pmv, use_container_width=True)

with tab2:
    st.subheader("LLM Orchestrator Decisions Log")
    df_dec = pd.DataFrame(data["decisions"])
    
    if df_dec.empty:
        st.info("No decision records found in SQLite runs.db database.")
    else:
        # Show decisions selector
        st.write("Below is a record of setpoint adjustments suggested by the LLM during the AI run:")
        
        # Display decisions in a clean dataframe
        display_cols = [
            "sim_time", "zone_name", "zone_temp", "zone_pmv",
            "prev_cooling_sp", "prev_heating_sp", "new_cooling_sp", "new_heating_sp"
        ]
        df_display = df_dec[display_cols].copy()
        df_display.columns = [
            "Simulation Time", "Zone", "Zone Temp (°C)", "PMV Index",
            "Prev Cool Setpoint", "Prev Heat Setpoint", "New Cool Setpoint", "New Heat Setpoint"
        ]
        st.dataframe(df_display, use_container_width=True)
        
        # Plot Setpoint Changes Timeline for Selected Zone
        selected_dec_zone = st.selectbox("Select Zone for Setpoint Timeline:", df_dec["zone_name"].unique())
        df_dec_zone = df_dec[df_dec["zone_name"] == selected_dec_zone]
        
        fig_sps = go.Figure()
        fig_sps.add_trace(go.Scatter(
            x=df_dec_zone["sim_time"], y=df_dec_zone["new_cooling_sp"],
            name="AI Cooling Setpoint", mode="lines+markers", line=dict(color="#f87171", shape="hv")
        ))
        fig_sps.add_trace(go.Scatter(
            x=df_dec_zone["sim_time"], y=df_dec_zone["new_heating_sp"],
            name="AI Heating Setpoint", mode="lines+markers", line=dict(color="#60a5fa", shape="hv")
        ))
        fig_sps.update_layout(
            title=f"AI Adjustments to Cooling and Heating Setpoints for {selected_dec_zone}",
            xaxis_title="Time",
            yaxis_title="Setpoint Temperature (°C)",
            template="plotly_dark",
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)"
        )
        st.plotly_chart(fig_sps, use_container_width=True)

with tab3:
    st.subheader("Raw Aggregated Timeseries")
    st.dataframe(df_ts, use_container_width=True)
