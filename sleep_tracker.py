import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta, time
from database import get_connection
import utils

def show_sleep_tracker():
    st.markdown('<div class="main-header">Sleep & Recovery Tracker</div>', unsafe_allow_html=True)
    
    conn = get_connection()
    
    # ----------------- DATA LOADING & METRICS -----------------
    
    df_sleep = pd.read_sql_query("SELECT * FROM sleep_logs ORDER BY date DESC", conn)
    
    # Calculate Weekly and Monthly Averages
    today = datetime.now().date()
    seven_days_ago = today - timedelta(days=7)
    thirty_days_ago = today - timedelta(days=30)
    
    df_weekly = df_sleep[pd.to_datetime(df_sleep['date']).dt.date >= seven_days_ago]
    df_monthly = df_sleep[pd.to_datetime(df_sleep['date']).dt.date >= thirty_days_ago]
    
    avg_sleep_weekly = df_weekly['total_hours'].mean() if not df_weekly.empty else 0.0
    avg_sleep_monthly = df_monthly['total_hours'].mean() if not df_monthly.empty else 0.0
    
    # Find current sleep quality
    latest_quality = df_sleep.iloc[0]['sleep_quality'] if not df_sleep.empty else "No logs"
    latest_hours = df_sleep.iloc[0]['total_hours'] if not df_sleep.empty else 0.0
    
    # Streaks
    streaks = utils.get_streaks()
    sleep_streak = streaks['sleep']['current']

    # KPI Row
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Last Night Sleep</div>
            <div class="metric-val">{latest_hours:.1f} hrs</div>
            <div class="metric-desc">Quality: {latest_quality}</div>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Weekly Average</div>
            <div class="metric-val">{avg_sleep_weekly:.1f} hrs</div>
            <div class="metric-desc">Target: 7-8 hours</div>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Monthly Average</div>
            <div class="metric-val">{avg_sleep_monthly:.1f} hrs</div>
            <div class="metric-desc">Long term tracking</div>
        </div>
        """, unsafe_allow_html=True)
    with col4:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Sleep Streak (>=6h)</div>
            <div class="metric-val">💤 {sleep_streak} days</div>
            <div class="metric-desc">Consistent recovery days</div>
        </div>
        """, unsafe_allow_html=True)

    # ----------------- TRACKER TABS -----------------
    tab_log, tab_history, tab_charts = st.tabs(["🛌 Log Sleep", "📜 Recovery History", "📊 Sleep Analysis"])
    
    with tab_log:
        st.markdown('<div class="section-header">Enter Last Night Sleep details</div>', unsafe_allow_html=True)
        
        log_col1, log_col2 = st.columns(2)
        
        with log_col1:
            log_date = st.date_input("Date of Waking Up", datetime.now())
            log_date_str = log_date.strftime("%Y-%m-%d")
            
            # Times inputs
            sleep_t = st.time_input("Sleep Time", time(23, 0))
            wake_t = st.time_input("Wake Time", time(7, 0))

        with log_col2:
            st.subheader("Calculation Preview")
            
            # Convert time to decimals
            sleep_dec = sleep_t.hour + (sleep_t.minute / 60.0)
            wake_dec = wake_t.hour + (wake_t.minute / 60.0)
            
            # Calculate sleep duration using modulo 24
            sleep_duration = (wake_dec - sleep_dec) % 24.0
            
            # Determine quality score
            if sleep_duration < 6.0:
                quality = "Poor"
                color = "red"
            elif sleep_duration < 7.0:
                quality = "Average"
                color = "orange"
            elif sleep_duration < 8.0:
                quality = "Good"
                color = "green"
            else:
                quality = "Excellent"
                color = "blue"
                
            st.markdown(f"""
            <div style="background-color: #f0f2f6; padding: 1.25rem; border-radius: 8px; margin-top: 1rem;">
                <p style="margin: 0; font-size: 1rem; color: #333;">Calculated Duration: <strong>{sleep_duration:.2f} hours</strong></p>
                <p style="margin: 5px 0 0 0; font-size: 1rem; color: #333;">Quality Rating: <strong style="color: {color};">{quality}</strong></p>
            </div>
            """, unsafe_allow_html=True)

        if st.button("Log Sleep"):
            cursor = conn.cursor()
            
            # 1. Insert/Replace sleep logs
            cursor.execute("""
            INSERT OR REPLACE INTO sleep_logs (date, sleep_time, wake_time, total_hours, sleep_quality)
            VALUES (?, ?, ?, ?, ?)
            """, (log_date_str, sleep_t.strftime("%H:%M"), wake_t.strftime("%H:%M"), sleep_duration, quality))
            
            # 2. Check/Insert planner entry for date, update sleep_actual hours
            cursor.execute("SELECT COUNT(*) FROM daily_planner WHERE date = ?", (log_date_str,))
            if cursor.fetchone()[0] == 0:
                cursor.execute("INSERT INTO daily_planner (date) VALUES (?)", (log_date_str,))
                
            cursor.execute("UPDATE daily_planner SET sleep_actual = ? WHERE date = ?", (sleep_duration, log_date_str))
            conn.commit()
            
            # 3. Update daily productivity score
            utils.update_daily_productivity(log_date_str)
            
            st.success(f"Logged {sleep_duration:.2f} hours of sleep for {log_date_str} (Quality: {quality})!")
            st.rerun()

    with tab_history:
        st.markdown('<div class="section-header">Sleep Log History</div>', unsafe_allow_html=True)
        
        if not df_sleep.empty:
            display_df = df_sleep.copy().rename(columns={
                'date': 'Date',
                'sleep_time': 'Sleep Time',
                'wake_time': 'Wake Time',
                'total_hours': 'Duration (hrs)',
                'sleep_quality': 'Quality'
            })
            st.dataframe(display_df[['Date', 'Sleep Time', 'Wake Time', 'Duration (hrs)', 'Quality']], 
                         use_container_width=True, hide_index=True)
        else:
            st.info("No sleep logs recorded yet. Track your recovery above!")

    with tab_charts:
        st.markdown('<div class="section-header">Sleep Trend & Recovery Charts</div>', unsafe_allow_html=True)
        
        if not df_sleep.empty:
            chart_col1, chart_col2 = st.columns(2)
            
            with chart_col1:
                st.subheader("Sleep Hours Trend")
                df_trend = df_sleep.sort_values('date').tail(15)  # show last 15 days
                fig_line = px.line(
                    df_trend,
                    x='date',
                    y='total_hours',
                    labels={'total_hours': 'Sleep Duration (hrs)', 'date': 'Date'},
                    markers=True,
                    color_discrete_sequence=['#ff7043']
                )
                fig_line.add_hline(y=7.0, line_dash="dash", line_color="green", annotation_text="Ideal (7h)")
                fig_line.add_hline(y=6.0, line_dash="dash", line_color="orange", annotation_text="Min (6h)")
                fig_line.update_layout(height=280, margin=dict(t=10, b=10, l=10, r=10))
                st.plotly_chart(fig_line, use_container_width=True)
                
            with chart_col2:
                st.subheader("Sleep Quality Distribution")
                quality_counts = df_sleep['sleep_quality'].value_counts()
                
                fig_pie = px.pie(
                    names=quality_counts.index,
                    values=quality_counts.values,
                    color=quality_counts.index,
                    color_discrete_sequence=['#4fc3f7', '#81c784', '#ffb74d', '#e57373']
                )
                fig_pie.update_layout(height=280, margin=dict(t=10, b=10, l=10, r=10))
                st.plotly_chart(fig_pie, use_container_width=True)
        else:
            st.info("Add some sleep logs to generate charts.")
            
    conn.close()
