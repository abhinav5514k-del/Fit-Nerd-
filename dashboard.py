import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
from database import get_connection
import utils

def show_dashboard():
    st.markdown('<div class="main-header">CA Final Productivity & Life Operating System</div>', unsafe_allow_html=True)
    
    conn = get_connection()
    cursor = conn.cursor()
    
    # ----------------- LOAD DATA & PREPARE METRICS -----------------
    today_str = datetime.now().strftime("%Y-%m-%d")
    
    # 1. Fetch Today's Planner
    cursor.execute("SELECT * FROM daily_planner WHERE date = ?", (today_str,))
    planner_row = cursor.fetchone()
    if not planner_row:
        # Create default row for today if not exists
        cursor.execute("INSERT OR IGNORE INTO daily_planner (date) VALUES (?)", (today_str,))
        conn.commit()
        cursor.execute("SELECT * FROM daily_planner WHERE date = ?", (today_str,))
        planner_row = cursor.fetchone()

    # Columns: 0:date, 1:study_pl, 2:study_ac, 3:gym_pl, 4:gym_ac, 5:sleep_pl, 6:sleep_ac,
    # 7:family_pl, 8:family_ac, 9:leisure_pl, 10:leisure_ac, 11:revision_pl,
    # 12:revision_ac, 13:mock_pl, 14:mock_ac, 15:other_pl, 16:other_ac
    
    study_ac = planner_row[2] or 0.0
    sleep_ac = planner_row[6] or 0.0
    
    # Workout status today
    cursor.execute("SELECT workout_type FROM workouts WHERE date = ?", (today_str,))
    wk_row = cursor.fetchone()
    workout_status = wk_row[0] if wk_row else "No log"
    
    # Today's Productivity Score
    cursor.execute("SELECT total_score FROM productivity_scores WHERE date = ?", (today_str,))
    ps_row = cursor.fetchone()
    today_prod_score = ps_row[0] if ps_row else 0.0
    if today_prod_score == 0.0:
        # Try to calculate on the fly
        today_prod_score = utils.update_daily_productivity(today_str) or 0.0

    # CA Final Syllabus Completion %
    df_ch = pd.read_sql_query("SELECT est_hours, completion_pct FROM chapters", conn)
    total_est = df_ch['est_hours'].sum()
    comp_weighted = (df_ch['est_hours'] * (df_ch['completion_pct'] / 100.0)).sum()
    syllabus_pct = (comp_weighted / total_est * 100.0) if total_est > 0 else 0.0

    # Calories & Protein Consumed today
    cursor.execute("SELECT SUM(calories), SUM(protein) FROM diet_logs WHERE date = ?", (today_str,))
    diet_row = cursor.fetchone()
    calories_today = diet_row[0] or 0.0
    protein_today = diet_row[1] or 0.0
    
    # User calorie/protein targets
    cursor.execute("SELECT calorie_target, protein_target FROM users WHERE id = 1")
    t_row = cursor.fetchone()
    calorie_target = t_row[0] if t_row else 2400.0
    protein_target = t_row[1] if t_row else 140.0

    # Countdown
    countdown_str, countdown_days = utils.get_countdown()
    
    # Streaks
    streaks = utils.get_streaks()

    # ----------------- MAIN METRICS ROW -----------------
    st.markdown('<div class="section-header">Today\'s Quick Stats</div>', unsafe_allow_html=True)
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Today's Study Hours</div>
            <div class="metric-val">{study_ac:.1f} hrs</div>
            <div class="metric-desc">Target vs Actual</div>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Today's Productivity</div>
            <div class="metric-val">{today_prod_score:.1f} / 100</div>
            <div class="metric-desc">Overall Life Score</div>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">CA Syllabus Completion</div>
            <div class="metric-val">{syllabus_pct:.1f}%</div>
            <div class="metric-desc">Overall CA Final progress</div>
        </div>
        """, unsafe_allow_html=True)
    with col4:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Today's Nutrition</div>
            <div class="metric-val" style="font-size: 1.35rem; padding-top: 0.4rem;">{calories_today:.0f}kcal / {protein_today:.0f}g P</div>
            <div class="metric-desc">Targets: {calorie_target:.0f}kcal / {protein_target:.0f}g</div>
        </div>
        """, unsafe_allow_html=True)

    col_s1, col_s2, col_s3, col_s4 = st.columns(4)
    with col_s1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Sleep Recovery</div>
            <div class="metric-val">{sleep_ac:.1f} hrs</div>
            <div class="metric-desc">Quality Score trend</div>
        </div>
        """, unsafe_allow_html=True)
    with col_s2:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Workout Status</div>
            <div class="metric-val" style="font-size: 1.4rem; padding-top: 0.35rem;">{workout_status}</div>
            <div class="metric-desc">Category logged today</div>
        </div>
        """, unsafe_allow_html=True)
    with col_s3:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Exam Countdown</div>
            <div class="metric-val" style="font-size: 1.3rem; padding-top: 0.45rem; color:#f87171;">{countdown_str}</div>
            <div class="metric-desc">Time left until exams</div>
        </div>
        """, unsafe_allow_html=True)
    with col_s4:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Study Streak</div>
            <div class="metric-val">🔥 {streaks['study']['current']} days</div>
            <div class="metric-desc">Longest: {streaks['study']['longest']} days</div>
        </div>
        """, unsafe_allow_html=True)

    # ----------------- TABS FOR DASHBOARD HOME -----------------
    tab_planner, tab_analytics, tab_reminders = st.tabs(["📅 Daily Planner Grid", "📈 Life Analytics", "🔔 Revision & Reminders"])
    
    with tab_planner:
        st.markdown('<div class="section-header">Module 1: Daily Time Planner & Variance Tracker</div>', unsafe_allow_html=True)
        st.write("Plan your day and track variances at the end of the day.")
        
        # Display Planner Input Table
        # Categories
        cats = [
            "Study", "Gym", "Sleep", "Family Time", 
            "Friends/Leisure", "Revision", "Mock Tests", "Other Activities"
        ]
        
        # Map categories to planner columns
        db_cols = {
            "Study": ("study_plan", "study_actual"),
            "Gym": ("gym_plan", "gym_actual"),
            "Sleep": ("sleep_plan", "sleep_actual"),
            "Family Time": ("family_plan", "family_actual"),
            "Friends/Leisure": ("leisure_plan", "leisure_actual"),
            "Revision": ("revision_plan", "revision_actual"),
            "Mock Tests": ("mock_plan", "mock_actual"),
            "Other Activities": ("other_plan", "other_actual")
        }

        # Build form inputs
        planner_date = st.date_input("Planner Date", datetime.now(), key="planner_date")
        planner_date_str = planner_date.strftime("%Y-%m-%d")

        # Fetch values for selected date
        cursor.execute("SELECT * FROM daily_planner WHERE date = ?", (planner_date_str,))
        p_data = cursor.fetchone()
        if not p_data:
            cursor.execute("INSERT OR IGNORE INTO daily_planner (date) VALUES (?)", (planner_date_str,))
            conn.commit()
            cursor.execute("SELECT * FROM daily_planner WHERE date = ?", (planner_date_str,))
            p_data = cursor.fetchone()

        # Map current values
        curr_vals = {
            "Study": (p_data[1], p_data[2]),
            "Gym": (p_data[3], p_data[4]),
            "Sleep": (p_data[5], p_data[6]),
            "Family Time": (p_data[7], p_data[8]),
            "Friends/Leisure": (p_data[9], p_data[10]),
            "Revision": (p_data[11], p_data[12]),
            "Mock Tests": (p_data[13], p_data[14]),
            "Other Activities": (p_data[15], p_data[16])
        }

        # User forms for planned hours
        st.subheader("Edit Planned & Actual Hours")
        
        with st.form("planner_form"):
            col_pl, col_ac = st.columns(2)
            
            with col_pl:
                st.write("**Planned Hours allocation**")
                pl_inputs = {}
                for cat in cats:
                    pl_inputs[cat] = st.number_input(f"Planned: {cat}", min_value=0.0, max_value=24.0, value=float(curr_vals[cat][0]), step=0.5)
            
            with col_ac:
                st.write("**Actual Hours spent**")
                ac_inputs = {}
                for cat in cats:
                    ac_inputs[cat] = st.number_input(f"Actual: {cat}", min_value=0.0, max_value=24.0, value=float(curr_vals[cat][1]), step=0.5)
            
            submitted = st.form_submit_button("Save Planner Entries")
            if submitted:
                # Update DB
                for cat in cats:
                    pl_col, ac_col = db_cols[cat]
                    cursor.execute(f"UPDATE daily_planner SET {pl_col} = ?, {ac_col} = ? WHERE date = ?", 
                                   (pl_inputs[cat], ac_inputs[cat], planner_date_str))
                conn.commit()
                
                # Update productivity score
                utils.update_daily_productivity(planner_date_str)
                st.success(f"Planner updated successfully for {planner_date_str}!")
                st.rerun()

        # Display Variance calculations
        st.write("---")
        st.subheader("Time Allocation & Variance Summary")
        
        # Load updated values
        cursor.execute("SELECT * FROM daily_planner WHERE date = ?", (planner_date_str,))
        updated_row = cursor.fetchone()
        
        df_variance = pd.DataFrame([
            {
                "Activity": cat,
                "Planned Hours": updated_row[i*2 + 1] or 0.0,
                "Actual Hours": updated_row[i*2 + 2] or 0.0,
                "Variance": (updated_row[i*2 + 2] or 0.0) - (updated_row[i*2 + 1] or 0.0)
            }
            for i, cat in enumerate(cats)
        ])
        
        st.table(df_variance)
        
        # Visualizations for Planner
        if df_variance["Planned Hours"].sum() > 0 or df_variance["Actual Hours"].sum() > 0:
            pc1, pc2 = st.columns(2)
            
            with pc1:
                st.subheader("Time Allocation Pie Chart (Actual)")
                fig_pl_pie = px.pie(
                    df_variance,
                    names="Activity",
                    values="Actual Hours",
                    color="Activity",
                    color_discrete_sequence=px.colors.qualitative.Pastel
                )
                fig_pl_pie.update_layout(height=280)
                st.plotly_chart(fig_pl_pie, use_container_width=True)
                
            with pc2:
                st.subheader("Planned vs Actual Time Comparison")
                # Melt for side-by-side bar chart
                df_melt = df_variance.melt(id_vars="Activity", value_vars=["Planned Hours", "Actual Hours"], var_name="Type", value_name="Hours")
                fig_pl_bar = px.bar(
                    df_melt,
                    x="Activity",
                    y="Hours",
                    color="Type",
                    barmode="group",
                    color_discrete_sequence=['#4fc3f7', '#81c784']
                )
                fig_pl_bar.update_layout(height=280, xaxis_tickangle=-45)
                st.plotly_chart(fig_pl_bar, use_container_width=True)

    with tab_analytics:
        st.markdown('<div class="section-header">Long Term Life Analytics</div>', unsafe_allow_html=True)
        
        # Fetch Productivity Trend
        df_ps = pd.read_sql_query("SELECT date, total_score, study_score, sleep_score, gym_score, diet_score FROM productivity_scores ORDER BY date", conn)
        
        if not df_ps.empty:
            st.subheader("Daily Productivity Score Trend")
            fig_ps_trend = px.line(
                df_ps,
                x='date',
                y='total_score',
                labels={'total_score': 'Productivity Score', 'date': 'Date'},
                markers=True,
                color_discrete_sequence=['#0288d1']
            )
            fig_ps_trend.add_hline(y=75.0, line_dash="dash", line_color="green", annotation_text="Target Line (75%)")
            fig_ps_trend.update_layout(height=300)
            st.plotly_chart(fig_ps_trend, use_container_width=True)
            
            # Show components trend
            st.subheader("Productivity Engine Components Breakdown")
            df_components = df_ps.melt(id_vars='date', value_vars=['study_score', 'sleep_score', 'gym_score', 'diet_score'], 
                                       var_name='Component', value_name='Score')
            fig_comp = px.line(
                df_components,
                x='date',
                y='Score',
                color='Component',
                title="Productivity Drivers",
                markers=True
            )
            fig_comp.update_layout(height=300)
            st.plotly_chart(fig_comp, use_container_width=True)
        else:
            st.info("Log daily habits to view productivity trends.")

        # Show Weekly Productivity Averages
        if not df_ps.empty:
            df_ps['date_dt'] = pd.to_datetime(df_ps['date'])
            df_ps['week'] = df_ps['date_dt'].dt.isocalendar().week
            df_weekly_avg = df_ps.groupby('week')['total_score'].mean().reset_index()
            
            st.subheader("Weekly Average Productivity Score")
            fig_weekly_prod = px.bar(
                df_weekly_avg,
                x='week',
                y='total_score',
                labels={'total_score': 'Average Score', 'week': 'Week No.'},
                color='total_score',
                color_continuous_scale='Blues',
                text_auto='.1f'
            )
            fig_weekly_prod.update_layout(height=280, coloraxis_showscale=False)
            st.plotly_chart(fig_weekly_prod, use_container_width=True)

    with tab_reminders:
        st.markdown('<div class="section-header">Revision Reminders & System Insights</div>', unsafe_allow_html=True)
        
        # 1. Revision Reminders:
        # Chapters that are completed but not revised, sorted by least recently updated
        df_rev_rem = pd.read_sql_query("""
            SELECT subject, chapter_num, chapter_name, last_updated 
            FROM chapters 
            WHERE status = 'Completed' 
            ORDER BY last_updated ASC
            LIMIT 5
        """, conn)
        
        st.subheader("📚 Chapters Pending Revision (Study completed but not revised)")
        if not df_rev_rem.empty:
            for idx, row in df_rev_rem.iterrows():
                last_dt = row['last_updated'] or "Long ago"
                st.warning(f"⚠️ **{row['subject']} - Chapter {row['chapter_num']}:** {row['chapter_name']} was completed on **{last_dt}**. Schedule 1.5 hours of revision!")
        else:
            st.success("🎉 Excellent! All completed chapters are revised or no chapters completed yet.")
            
        # 2. Insights Engine
        st.write("---")
        st.subheader("💡 AI Life Coach Insights")
        
        insights = utils.generate_insights()
        for ins in insights:
            st.info(ins)
            
    conn.close()
