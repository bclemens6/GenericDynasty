import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

# --- CONFIGURATION ---
st.set_page_config(page_title="Dynasty Cohort Explorer", layout="wide")
st.title("Dynasty Cohort Analysis: Value vs. Production")

# --- LOAD DATA ---
@st.cache_data
def load_data():
    df_val = pd.read_csv('generic_values.csv')
    df_pts = pd.read_csv('generic_points.csv')
    try:
        df_mem = pd.read_csv('generic_cohort_members.csv')
    except FileNotFoundError:
        df_mem = pd.DataFrame()
    return df_val, df_pts, df_mem

try:
    df_val, df_pts, df_members = load_data()
except FileNotFoundError:
    st.error("Missing CSVs. Please run the generation script first.")
    st.stop()

# --- SIDEBAR CONTROLS ---
st.sidebar.header("Global Settings")
available_assets = sorted(df_val['asset_name'].unique())
# Default selection
default_idx = available_assets.index("WR15") if "WR15" in available_assets else 0
selected_assets = st.sidebar.multiselect("Select Assets", options=available_assets, default=[available_assets[default_idx]])

# --- TABS ---
tab1, tab2, tab3 = st.tabs(["📈 Value vs. Points", "📅 Date Comparison", "👥 Cohort Members"])

# ==========================================
# TAB 1: GRAPH
# ==========================================
with tab1:
    col1, col2 = st.columns(2)
    with col1: show_points = st.checkbox("Show Points", value=True)
    with col2: smooth = st.slider("Smoothing", 1, 30, 7)
    height = st.sidebar.slider("Graph Height", 4.0, 12.0, 6.0)

    plt.style.use('dark_background')
    fig, ax1 = plt.subplots(figsize=(12, height))
    fig.patch.set_facecolor('#0e1117')
    ax1.set_facecolor('#0e1117')

    val_colors = ['#e41a1c', '#ff7f00', '#ffff33', '#f781bf', '#a65628']
    pt_colors = ['#377eb8', '#4daf4a', '#984ea3', '#00ced1', '#1f77b4']
    idx = 0
    ax2 = ax1.twinx() if show_points else None
    lines = []

    for asset in selected_assets:
        # Value
        v_data = df_val[df_val['asset_name'] == asset].sort_values('day_number')
        if not v_data.empty:
            v_data = v_data.set_index('day_number').reindex(range(0, 185))
            smoothed = v_data['avg_value'].interpolate().rolling(window=smooth, min_periods=1).mean()
            l, = ax1.plot(smoothed.index, smoothed, label=f"{asset} (Val)", color=val_colors[idx%5], lw=2.5)
            lines.append(l)

        # Points
        if show_points:
            p_data = df_pts[df_pts['asset_name'] == asset].sort_values('week')
            if not p_data.empty:
                x = (p_data['week'] - 1) * 7 + 67
                m = ax2.scatter(x, p_data['avg_points'], label=f"{asset} (Pts)", color=pt_colors[idx%5], marker='D', s=40)
                ax2.vlines(x, 0, p_data['avg_points'], color=pt_colors[idx%5], alpha=0.3)
                lines.append(m)
        idx += 1

    ax1.set_xlabel("Season Timeline", color='white')
    ax1.set_ylabel("Dynasty Value", color='white', fontweight='bold')
    ax1.set_xlim(0, 184)
    ax1.set_xticks([0, 31, 62, 92, 123, 153, 184])
    ax1.set_xticklabels(['Jul 1', 'Aug 1', 'Sep 1', 'Oct 1', 'Nov 1', 'Dec 1', 'Jan 1'], color='white')
    ax1.spines['top'].set_visible(False)
    ax1.spines['right'].set_visible(False if not ax2 else True)
    
    if ax2: ax2.set_ylabel("Avg Weekly Points", color='#00ced1', fontweight='bold')
    
    labs = [l.get_label() for l in lines]
    leg = ax1.legend(lines, labs, loc='upper left', facecolor='#0e1117', edgecolor='white')
    for t in leg.get_texts(): t.set_color("white")

    st.pyplot(fig, use_container_width=True)

# ==========================================
# TAB 2: COMPARISON (With PPG)
# ==========================================
with tab2:
    st.subheader("Season Window Performance")
    dates = pd.date_range("2024-07-01", "2024-12-31").strftime("%b %d").tolist()
    d_map = {d: i for i, d in enumerate(dates)}
    c1, c2 = st.columns(2)
    s_lbl = c1.selectbox("Start", dates, 0)
    e_lbl = c2.selectbox("End", dates, len(dates)-1)
    
    res = []
    for asset in selected_assets:
        v_sub = df_val[df_val['asset_name'] == asset]
        p_sub = df_pts[df_pts['asset_name'] == asset]
        
        # 1. Get Value
        def gv(d): 
            r = v_sub[v_sub['day_number'] == d]
            return r.iloc[0]['avg_value'] if not r.empty else 0
            
        vs, ve = gv(d_map[s_lbl]), gv(d_map[e_lbl])
        pct = ((ve - vs) / vs * 100) if vs > 0 else 0

        # 2. Get Points & PPG
        ws, we = max(1, int((d_map[s_lbl]-60)/7)), max(1, int((d_map[e_lbl]-60)/7))
        pts_slice = p_sub[(p_sub['week'] >= ws) & (p_sub['week'] <= we)]
        
        total_pts = pts_slice['avg_points'].sum()
        avg_ppg = pts_slice['avg_points'].mean() if not pts_slice.empty else 0
        
        # 3. Get Age
        if not df_members.empty:
            mem_sub = df_members[df_members['cohort'] == asset]
            if not mem_sub.empty:
                avg_age = mem_sub['age'].mean()
                age_str = f"{avg_age:.1f}"
            else:
                age_str = "-"
        else:
            age_str = "-"

        res.append({
            "Asset": asset,
            "Avg Age": age_str,
            "Start Value": int(vs),
            "End Value": int(ve),
            "% Change": f"{pct:+.1f}%",
            "Total PAR": f"{total_pts:.1f}",
            "Avg PAR PG": f"{avg_ppg:.1f}"
        })
        
    if res:
        res_df = pd.DataFrame(res)
        def highlight_change(val):
            if "%" in val:
                num = float(val.strip('%'))
                color = '#4daf4a' if num > 0 else '#e41a1c' if num < 0 else 'white'
                return f'color: {color}; font-weight: bold'
            return ''
        st.dataframe(res_df.style.applymap(highlight_change, subset=['% Change']), use_container_width=True)
    else:
        st.info("Select assets to compare.")

# ==========================================
# TAB 3: COHORT VIEWER
# ==========================================
with tab3:
    st.subheader("Cohort Composition & Age Analysis")
    
    if df_members.empty:
        st.info("No data.")
    else:
        relevant = df_members[df_members['cohort'].isin(selected_assets)].copy()
        
        relevant['display_name'] = relevant.apply(
            lambda x: f"{x['player_name']} ({x['age']})" if pd.notnull(x['age']) else x['player_name'], axis=1
        )

        for cohort in relevant['cohort'].unique():
            st.divider()
            c_data = relevant[relevant['cohort'] == cohort]
            
            # Stats
            age_stats = c_data.groupby('season')['age'].agg(['mean', 'std']).reset_index()
            overall_age = c_data['age'].mean()
            overall_std = c_data['age'].std()
            
            st.markdown(f"### {cohort}")
            st.markdown(f"**Overall Avg Age:** {overall_age:.1f} ± {overall_std:.1f} years")
            
            if 'start_rank' in c_data.columns:
                pivot = c_data.pivot(index='start_rank', columns='season', values='display_name')
                st.dataframe(pivot, use_container_width=True)
                
                st.caption("Average Age by Year:")
                m_cols = st.columns(len(age_stats))
                for i, row in age_stats.iterrows():
                    m_cols[i].metric(f"{int(row['season'])}", f"{row['mean']:.1f}", f"± {row['std']:.1f}")