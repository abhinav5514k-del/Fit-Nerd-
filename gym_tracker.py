import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta
from database import get_connection
import utils

def show_gym_tracker():
    st.markdown('<div class="main-header">Gym & Fitness Tracker</div>', unsafe_allow_html=True)
    
    conn = get_connection()
    
    # ----------------- DATA LOADING & METRICS -----------------
    
    # Load workouts data
    df_workouts = pd.read_sql_query("SELECT * FROM workouts ORDER BY date DESC", conn)
    
    # Calculate Weekly Workout Count
    today = datetime.now().date()
    start_of_week = today - timedelta(days=today.weekday())  # Monday
    df_weekly = df_workouts[pd.to_datetime(df_workouts['date']).dt.date >= start_of_week]
    
    # Count unique workout days this week
    weekly_workout_days = df_weekly[df_weekly['workout_type'] != 'Rest Day']['date'].nunique()
    
    # Muscle Group Frequency
    workout_counts = df_workouts['workout_type'].value_counts()
    
    # Training Consistency %
    # Number of active days logged in the last 30 days / 30 * 100
    thirty_days_ago = today - timedelta(days=30)
    df_last_30 = df_workouts[pd.to_datetime(df_workouts['date']).dt.date >= thirty_days_ago]
    active_days_count = df_last_30[df_last_30['workout_type'] != 'Rest Day']['date'].nunique()
    consistency_pct = (active_days_count / 30.0) * 100.0 if len(df_last_30) > 0 else 0.0
    # Let's scale it so that 4 workouts/week (17 per month) is 100%
    consistency_target_pct = min(100.0, (active_days_count / 16.0) * 100.0)
    
    # Fetch current gym streak
    streaks = utils.get_streaks()
    gym_streak = streaks['gym']['current']

    # KPI Row
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Workouts This Week</div>
            <div class="metric-val">{weekly_workout_days} / 5</div>
            <div class="metric-desc">Target: 5 sessions/week</div>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Monthly Consistency</div>
            <div class="metric-val">{consistency_target_pct:.1f}%</div>
            <div class="metric-desc">Based on 16 target workouts/mo</div>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Active Days (30d)</div>
            <div class="metric-val">{active_days_count} days</div>
            <div class="metric-desc">Out of 30 days</div>
        </div>
        """, unsafe_allow_html=True)
    with col4:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Active Gym Streak</div>
            <div class="metric-val">🔥 {gym_streak} days</div>
            <div class="metric-desc">Consecutive days active</div>
        </div>
        """, unsafe_allow_html=True)

    # ----------------- TRACKER TABS -----------------
    tab_log, tab_history, tab_charts = st.tabs(["🏋️ Log Workout", "📜 Exercise Logs", "📊 Consistency & Trends"])
    
    with tab_log:
        st.markdown('<div class="section-header">Enter Workout Details</div>', unsafe_allow_html=True)
        
        # Grid layout for inputs
        in_col1, in_col2 = st.columns(2)
        
        with in_col1:
            workout_opts = ["Push Day", "Pull Day", "Leg Day", "Cardio", "Rest Day"]
            sel_type = st.selectbox("Workout Type", workout_opts)
            
            log_date = st.date_input("Date", datetime.now())
            log_date_str = log_date.strftime("%Y-%m-%d")
            
            duration = st.number_input("Duration (minutes)", min_value=0.0, max_value=240.0, value=60.0 if sel_type != "Rest Day" else 0.0, step=5.0)

        with in_col2:
            if sel_type != "Rest Day":
                exercise = st.text_input("Exercise Name", placeholder="e.g. Bench Press, Squats")
                sets = st.number_input("Sets", min_value=1, max_value=20, value=3)
                reps = st.number_input("Reps", min_value=1, max_value=100, value=10)
                weight = st.number_input("Weight Used (kgs)", min_value=0.0, max_value=500.0, value=0.0, step=2.5)
            else:
                st.info("Planned rest day! Just hit 'Save Log' below to track recovery.")
                exercise = "Rest"
                sets = 0
                reps = 0
                weight = 0.0
                
        if st.button("Save Workout Log"):
            cursor = conn.cursor()
            
            # 1. Insert into workouts table
            cursor.execute("""
            INSERT INTO workouts (date, workout_type, exercise_name, sets, reps, weight, duration)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (log_date_str, sel_type, exercise, sets, reps, weight, duration))
            
            # 2. Check/Insert planner entry for date, update gym_actual hours
            cursor.execute("SELECT COUNT(*) FROM daily_planner WHERE date = ?", (log_date_str,))
            if cursor.fetchone()[0] == 0:
                cursor.execute("INSERT INTO daily_planner (date) VALUES (?)", (log_date_str,))
                
            cursor.execute("SELECT gym_actual FROM daily_planner WHERE date = ?", (log_date_str,))
            curr_gym_h = cursor.fetchone()[0] or 0.0
            
            new_gym_h = curr_gym_h + (duration / 60.0)
            
            cursor.execute("UPDATE daily_planner SET gym_actual = ? WHERE date = ?", (new_gym_h, log_date_str))
            conn.commit()
            
            # 3. Update daily productivity score
            utils.update_daily_productivity(log_date_str)
            
            st.success(f"Logged: {sel_type} - {exercise} on {log_date_str}!")
            st.rerun()

    with tab_history:
        st.markdown('<div class="section-header">Workout History</div>', unsafe_allow_html=True)
        
        if not df_workouts.empty:
            # Filter by date or type
            hist_col1, hist_col2 = st.columns(2)
            with hist_col1:
                filter_type = st.selectbox("Filter by Workout Type", ["All"] + workout_opts)
            with hist_col2:
                # Search exercise
                search_ex = st.text_input("Search Exercise")
                
            display_df = df_workouts.copy()
            if filter_type != "All":
                display_df = display_df[display_df['workout_type'] == filter_type]
            if search_ex:
                display_df = display_df[display_df['exercise_name'].str.contains(search_ex, case=False, na=False)]
                
            display_df = display_df.rename(columns={
                'date': 'Date',
                'workout_type': 'Workout Type',
                'exercise_name': 'Exercise',
                'sets': 'Sets',
                'reps': 'Reps',
                'weight': 'Weight (kg)',
                'duration': 'Duration (mins)'
            })
            st.dataframe(display_df[['Date', 'Workout Type', 'Exercise', 'Sets', 'Reps', 'Weight (kg)', 'Duration (mins)']], 
                         use_container_width=True, hide_index=True)
        else:
            st.info("No workouts logged yet. Get started in the 'Log Workout' tab!")

    with tab_charts:
        st.markdown('<div class="section-header">Gym Analytics</div>', unsafe_allow_html=True)
        
        if not df_workouts.empty:
            chart_col1, chart_col2 = st.columns(2)
            
            with chart_col1:
                st.subheader("Workout Type Distribution")
                fig_pie = px.pie(
                    names=workout_counts.index,
                    values=workout_counts.values,
                    color=workout_counts.index,
                    color_discrete_sequence=px.colors.qualitative.Pastel
                )
                fig_pie.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=280)
                st.plotly_chart(fig_pie, use_container_width=True)
                
            with chart_col2:
                st.subheader("Weekly Activity Summary")
                # Group by date of workout and sum durations
                df_dur = df_workouts.groupby('date')['duration'].sum().reset_index()
                df_dur = df_dur.sort_values('date').tail(7)
                
                fig_bar = px.bar(
                    df_dur,
                    x='date',
                    y='duration',
                    labels={'duration': 'Duration (mins)', 'date': 'Date'},
                    color='duration',
                    color_continuous_scale='Mint',
                    text_auto=True
                )
                fig_bar.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=280, coloraxis_showscale=False)
                st.plotly_chart(fig_bar, use_container_width=True)

            # Weekly progress for a specific exercise
            st.subheader("Exercise Volume & Progress Tracker")
            exercises_list = sorted(df_workouts[df_workouts['exercise_name'] != 'Rest']['exercise_name'].unique().tolist())
            if exercises_list:
                sel_ex_track = st.selectbox("Select Exercise to Track", exercises_list)
                df_ex = df_workouts[df_workouts['exercise_name'] == sel_ex_track].copy()
                df_ex['Estimated 1RM'] = df_ex['weight'] * (1 + df_ex['reps']/30.0)  # Epley formula
                df_ex = df_ex.sort_values('date')
                
                fig_prog = px.line(
                    df_ex,
                    x='date',
                    y='weight',
                    title=f"Max Weight Lifted for {sel_ex_track} over time",
                    markers=True
                )
                st.plotly_chart(fig_prog, use_container_width=True)
            else:
                st.info("Log some exercises to track strength progression.")
        else:
            st.info("Add some workouts in the logs to generate charts.")
            
    conn.close()
