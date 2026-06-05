import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
from database import get_connection
import utils

def show_study_tracker():
    st.markdown('<div class="main-header">CA Final Study Tracker</div>', unsafe_allow_html=True)
    
    conn = get_connection()
    
    # ----------------- DATA LOADING & METRICS -----------------
    
    # Fetch chapters progress
    df_ch = pd.read_sql_query("SELECT * FROM chapters", conn)
    
    # Calculate overall metrics
    total_chapters = len(df_ch)
    completed_chapters = len(df_ch[df_ch['status'] == 'Completed'])
    revised_chapters = len(df_ch[df_ch['status'] == 'Revised'])
    in_progress_chapters = len(df_ch[df_ch['status'] == 'In Progress'])
    
    # Total hours invested from planner
    df_planner = pd.read_sql_query("SELECT study_actual, revision_actual, date FROM daily_planner", conn)
    total_study_hours = df_planner['study_actual'].sum()
    
    # Syllabus completion % (weighted by estimated hours)
    df_ch['completed_weighted'] = df_ch['est_hours'] * (df_ch['completion_pct'] / 100.0)
    total_est_hours = df_ch['est_hours'].sum()
    completed_est_hours = df_ch['completed_weighted'].sum()
    overall_comp_pct = (completed_est_hours / total_est_hours * 100.0) if total_est_hours > 0 else 0.0
    
    # Remaining chapters
    remaining_ch = df_ch[df_ch['completion_pct'] < 100.0]
    remaining_hours = sum(remaining_ch['est_hours'] * (1.0 - remaining_ch['completion_pct']/100.0))
    
    # Calculate average study hours per day in the last 7 days
    today = datetime.now().date()
    seven_days_ago = today - timedelta(days=7)
    df_last_7 = df_planner[pd.to_datetime(df_planner['date']).dt.date >= seven_days_ago]
    avg_study_daily = df_last_7['study_actual'].mean() if not df_last_7.empty else 0.0
    
    # Expected completion date
    if avg_study_daily > 0.5:
        days_req = remaining_hours / avg_study_daily
        expected_date = today + timedelta(days=int(days_req))
        expected_date_str = expected_date.strftime("%B %d, %Y")
    else:
        expected_date_str = "TBD (Log study hours)"

    # Count countdown
    countdown_text, _ = utils.get_countdown()

    # KPI Row
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Syllabus Complete</div>
            <div class="metric-val">{overall_comp_pct:.1f}%</div>
            <div class="metric-desc">Weighted by est. hours</div>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Total Hours Invested</div>
            <div class="metric-val">{total_study_hours:.1f}h</div>
            <div class="metric-desc">Study + Revision</div>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Est. Completion Date</div>
            <div class="metric-val" style="font-size: 1.35rem; padding-top: 0.4rem;">{expected_date_str}</div>
            <div class="metric-desc">Based on 7-day average</div>
        </div>
        """, unsafe_allow_html=True)
    with col4:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">ICAI Exam Countdown</div>
            <div class="metric-val" style="font-size: 1.35rem; padding-top: 0.4rem;">{countdown_text}</div>
            <div class="metric-desc">Exam Target Date</div>
        </div>
        """, unsafe_allow_html=True)

    # ----------------- TABS FOR TRACKER -----------------
    tab_log, tab_master, tab_charts = st.tabs(["📝 Daily Log & Goals", "📚 Chapter Master", "📊 Progress Charts"])
    
    with tab_log:
        st.markdown('<div class="section-header">Daily Study Goal & End-of-Day Logger</div>', unsafe_allow_html=True)
        
        # Grid layout for Logging
        log_col1, log_col2 = st.columns(2)
        
        with log_col1:
            st.subheader("Set Study Goal for Today")
            
            # Form elements
            subjects = ["FR", "AFM", "Audit", "DT", "IDT", "IBS"]
            sel_subject = st.selectbox("Select Subject", subjects, key="goal_subj")
            
            # Load chapters for subject
            ch_sub = df_ch[df_ch['subject'] == sel_subject]
            ch_options = {row['chapter_name']: row['id'] for _, row in ch_sub.iterrows()}
            
            sel_ch_name = st.selectbox("Select Chapter", list(ch_options.keys()), key="goal_ch")
            sel_ch_id = ch_options[sel_ch_name]
            
            target_h = st.number_input("Target Hours", min_value=0.0, max_value=16.0, value=2.0, step=0.5, key="goal_hours")
            target_comp = st.slider("Target Completion % Increase", 0, 100, 25, key="goal_comp")
            
            if st.button("Set Goal"):
                # Insert a log row with actuals as 0
                cursor = conn.cursor()
                today_str = datetime.now().strftime("%Y-%m-%d")
                
                # Check if planner entry exists for today, insert if not
                cursor.execute("SELECT COUNT(*) FROM daily_planner WHERE date = ?", (today_str,))
                if cursor.fetchone()[0] == 0:
                    cursor.execute("INSERT INTO daily_planner (date) VALUES (?)", (today_str,))
                
                # Write study log
                cursor.execute("""
                INSERT INTO study_logs (date, subject, chapter_id, target_hours, target_completion, actual_hours, actual_completion, status)
                VALUES (?, ?, ?, ?, ?, 0.0, 0.0, 'In Progress')
                """, (today_str, sel_subject, sel_ch_id, target_h, target_comp))
                
                # Update planner planned hours
                cursor.execute("SELECT study_plan FROM daily_planner WHERE date = ?", (today_str,))
                curr_plan = cursor.fetchone()[0] or 0.0
                cursor.execute("UPDATE daily_planner SET study_plan = ? WHERE date = ?", (curr_plan + target_h, today_str))
                
                conn.commit()
                st.success(f"Goal set! Planned {target_h}h for {sel_subject}: {sel_ch_name}")
                st.rerun()

        with log_col2:
            st.subheader("Log Actual Study Progress")
            
            sel_subject_act = st.selectbox("Select Subject", subjects, key="act_subj")
            ch_sub_act = df_ch[df_ch['subject'] == sel_subject_act]
            ch_options_act = {row['chapter_name']: row['id'] for _, row in ch_sub_act.iterrows()}
            
            sel_ch_name_act = st.selectbox("Select Chapter", list(ch_options_act.keys()), key="act_ch")
            sel_ch_id_act = ch_options_act[sel_ch_name_act]
            
            # Fetch current completion % of the chapter to pre-fill slider
            cursor = conn.cursor()
            cursor.execute("SELECT completion_pct, status FROM chapters WHERE id = ?", (sel_ch_id_act,))
            ch_row = cursor.fetchone()
            current_pct = ch_row[0] if ch_row else 0.0
            current_status = ch_row[1] if ch_row else "Not Started"
            
            act_h = st.number_input("Actual Study Hours", min_value=0.0, max_value=16.0, value=2.0, step=0.5, key="act_hours")
            
            new_pct = st.slider("Total Chapter Completion %", 0, 100, int(current_pct), key="act_comp")
            
            status_opts = ["Not Started", "In Progress", "Completed", "Revised"]
            sel_status = st.selectbox("Status", status_opts, index=status_opts.index(current_status) if current_status in status_opts else 1)
            
            log_date = st.date_input("Date of Study", datetime.now())
            log_date_str = log_date.strftime("%Y-%m-%d")
            
            if st.button("Log Progress"):
                cursor = conn.cursor()
                
                # 1. Check/Insert planner entry for date
                cursor.execute("SELECT COUNT(*) FROM daily_planner WHERE date = ?", (log_date_str,))
                if cursor.fetchone()[0] == 0:
                    cursor.execute("INSERT INTO daily_planner (date) VALUES (?)", (log_date_str,))
                
                # 2. Insert study log history
                cursor.execute("""
                INSERT INTO study_logs (date, subject, chapter_id, target_hours, target_completion, actual_hours, actual_completion, status)
                VALUES (?, ?, ?, 0.0, 0.0, ?, ?, ?)
                """, (log_date_str, sel_subject_act, sel_ch_id_act, act_h, new_pct, sel_status))
                
                # 3. Update chapter master current state
                cursor.execute("""
                UPDATE chapters 
                SET completion_pct = ?, status = ?, last_updated = ?
                WHERE id = ?
                """, (new_pct, sel_status, log_date_str, sel_ch_id_act))
                
                # 4. Add actual hours to daily_planner study_actual
                cursor.execute("SELECT study_actual, revision_actual FROM daily_planner WHERE date = ?", (log_date_str,))
                planner_act = cursor.fetchone()
                curr_act_study = planner_act[0] if planner_act else 0.0
                curr_act_rev = planner_act[1] if planner_act else 0.0
                
                new_act_study = curr_act_study + act_h
                new_act_rev = curr_act_rev
                
                if sel_status == "Revised":
                    new_act_rev = curr_act_rev + act_h
                    
                cursor.execute("""
                UPDATE daily_planner 
                SET study_actual = ?, revision_actual = ? 
                WHERE date = ?
                """, (new_act_study, new_act_rev, log_date_str))
                
                conn.commit()
                
                # 5. Recompute and save productivity score for this date
                utils.update_daily_productivity(log_date_str)
                
                st.success(f"Logged {act_h}h study for {sel_subject_act}: {sel_ch_name_act} ({new_pct}% complete, Status: {sel_status})!")
                st.rerun()

        # Display today's logged study activities
        st.write("---")
        st.subheader("Logged Sessions for Selected Date")
        view_date = st.date_input("View logs for:", datetime.now())
        view_date_str = view_date.strftime("%Y-%m-%d")
        
        df_logs_today = pd.read_sql_query("""
            SELECT sl.date, sl.subject, c.chapter_name, sl.actual_hours, sl.actual_completion, sl.status 
            FROM study_logs sl
            JOIN chapters c ON sl.chapter_id = c.id
            WHERE sl.date = ? AND sl.actual_hours > 0
        """, conn, params=(view_date_str,))
        
        if not df_logs_today.empty:
            st.dataframe(df_logs_today, use_container_width=True)
        else:
            st.info(f"No study sessions logged on {view_date_str}.")

    with tab_master:
        st.markdown('<div class="section-header">ICAI Chapter Master & Details</div>', unsafe_allow_html=True)
        
        selected_subject_filter = st.selectbox("Filter by Subject", ["All", "FR", "AFM", "Audit", "DT", "IDT", "IBS"])
        
        if selected_subject_filter == "All":
            display_df = df_ch.copy()
        else:
            display_df = df_ch[df_ch['subject'] == selected_subject_filter].copy()
            
        display_df = display_df.rename(columns={
            'chapter_num': 'Chapter No.',
            'chapter_name': 'Chapter Name',
            'weightage': 'ICAI Weightage',
            'est_hours': 'Est. Hours Required',
            'completion_pct': 'Completion %',
            'status': 'Status',
            'last_updated': 'Last Studied Date'
        })
        
        st.dataframe(display_df[['subject', 'Chapter No.', 'Chapter Name', 'ICAI Weightage', 'Est. Hours Required', 'Completion %', 'Status', 'Last Studied Date']], 
                     use_container_width=True, hide_index=True)

        st.subheader("Remaining Chapters Checklist")
        rem_df = df_ch[df_ch['completion_pct'] < 100.0].copy()
        if not rem_df.empty:
            st.dataframe(rem_df[['subject', 'chapter_num', 'chapter_name', 'weightage', 'est_hours', 'completion_pct']], 
                         use_container_width=True, hide_index=True)
        else:
            st.success("🎉 Outstanding! You have completed 100% of the syllabus!")

    with tab_charts:
        st.markdown('<div class="section-header">Study Tracking Visualizations</div>', unsafe_allow_html=True)
        
        chart_col1, chart_col2 = st.columns(2)
        
        with chart_col1:
            st.subheader("Syllabus Completion Gauge")
            
            # Progress Gauge
            fig_gauge = go.Figure(go.Indicator(
                mode = "gauge+number",
                value = overall_comp_pct,
                domain = {'x': [0, 1], 'y': [0, 1]},
                title = {'text': "Overall Syllabus Completion", 'font': {'size': 18}},
                gauge = {
                    'axis': {'range': [0, 100], 'tickwidth': 1, 'tickcolor': "darkblue"},
                    'bar': {'color': "#0288d1"},
                    'bgcolor': "white",
                    'borderwidth': 2,
                    'bordercolor': "gray",
                    'steps': [
                        {'range': [0, 50], 'color': '#ffebee'},
                        {'range': [50, 80], 'color': '#e8f5e9'},
                        {'range': [80, 100], 'color': '#e3f2fd'}
                    ],
                    'threshold': {
                        'line': {'color': "red", 'width': 4},
                        'thickness': 0.75,
                        'value': 95
                    }
                }
            ))
            fig_gauge.update_layout(height=280, margin=dict(t=30, b=0, l=30, r=30))
            st.plotly_chart(fig_gauge, use_container_width=True)
            
        with chart_col2:
            st.subheader("Subject-wise Progress")
            
            df_subj_avg = df_ch.groupby('subject')['completion_pct'].mean().reset_index()
            
            fig_subj = px.bar(
                df_subj_avg,
                x='completion_pct',
                y='subject',
                orientation='h',
                labels={'completion_pct': 'Completion %', 'subject': 'Subject'},
                color='completion_pct',
                color_continuous_scale='Blues',
                text_auto='.1f'
            )
            fig_subj.update_layout(height=280, margin=dict(t=20, b=20, l=20, r=20), coloraxis_showscale=False)
            st.plotly_chart(fig_subj, use_container_width=True)

        st.subheader("Study Hours Investment over time")
        
        # Aggregate study hours per day
        df_agg_study = df_planner.groupby('date')[['study_actual', 'revision_actual']].sum().reset_index()
        df_agg_study = df_agg_study.sort_values('date').tail(15)  # show last 15 days
        
        if not df_agg_study.empty and df_agg_study['study_actual'].sum() > 0:
            fig_trend = px.line(
                df_agg_study,
                x='date',
                y=['study_actual', 'revision_actual'],
                labels={'value': 'Hours', 'variable': 'Category', 'date': 'Date'},
                title="Actual Study vs Revision Hours (Last 15 logs)",
                markers=True
            )
            fig_trend.update_layout(height=300)
            st.plotly_chart(fig_trend, use_container_width=True)
        else:
            st.info("Log daily study or planner actual hours to generate trend lines.")
            
    conn.close()
