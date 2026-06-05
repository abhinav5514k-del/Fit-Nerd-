import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os
from fpdf import FPDF

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fit_nerd.db")

def get_connection():
    return sqlite3.connect(DB_PATH)

# Inject custom CSS for premium looks
def inject_custom_css():
    import streamlit as st
    
    # Check current theme from DB
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT theme, name FROM users WHERE id = 1")
    row = cursor.fetchone()
    theme = row[0] if row else "Dark"
    user_name = row[1] if row else "CA Student"
    conn.close()
    
    if theme == "Dark":
        bg_color = "#0e1117"
        card_bg = "#1e222b"
        text_color = "#ffffff"
        sub_text = "#a3b1c6"
        border_color = "#2d3139"
        accent_color = "#4fc3f7"
        accent_g = "linear-gradient(135deg, #4fc3f7 0%, #0288d1 100%)"
        card_shadow = "rgba(0, 0, 0, 0.4) 0px 8px 24px"
    else:
        bg_color = "#f8f9fa"
        card_bg = "#ffffff"
        text_color = "#1f2937"
        sub_text = "#6b7280"
        border_color = "#e5e7eb"
        accent_color = "#0288d1"
        accent_g = "linear-gradient(135deg, #0288d1 0%, #01579b 100%)"
        card_shadow = "rgba(149, 157, 165, 0.1) 0px 8px 24px"

    st.markdown(f"""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap');
        
        /* Apply font to standard text components while preserving icon fonts */
        html, body, [data-testid='stWidgetLabel'], [data-testid='stMarkdownContainer'] p, 
        .stButton button, .stSelectbox, .stInput, .stSlider, .stHeader, h1, h2, h3, h4, h5, h6,
        .main-header, .section-header, .metric-title, .metric-val, .metric-desc, .streak-badge, .countdown-container {{
            font-family: 'Outfit', sans-serif;
        }}
        .stApp {{
            font-family: 'Outfit', sans-serif;
        }}
        
        .main-header {{
            font-size: 2.2rem;
            font-weight: 700;
            background: linear-gradient(90deg, #4fc3f7, #0288d1);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 0.5rem;
        }}
        
        .section-header {{
            font-size: 1.5rem;
            font-weight: 600;
            color: {text_color};
            margin-top: 1.5rem;
            margin-bottom: 1rem;
            border-bottom: 2px solid {border_color};
            padding-bottom: 0.3rem;
        }}

        /* Premium Card Layout */
        .metric-card {{
            background-color: {card_bg};
            border: 1px solid {border_color};
            border-radius: 12px;
            padding: 1.25rem;
            box-shadow: {card_shadow};
            transition: all 0.3s ease;
            margin-bottom: 1rem;
        }}
        
        .metric-card:hover {{
            transform: translateY(-3px);
            box-shadow: 0 12px 30px rgba(0,0,0,0.15);
            border-color: {accent_color};
        }}
        
        .metric-title {{
            font-size: 0.85rem;
            color: {sub_text};
            text-transform: uppercase;
            letter-spacing: 0.5px;
            font-weight: 600;
            margin-bottom: 0.25rem;
        }}
        
        .metric-val {{
            font-size: 1.8rem;
            font-weight: 700;
            color: {text_color};
            margin-bottom: 0.1rem;
        }}
        
        .metric-desc {{
            font-size: 0.75rem;
            color: {accent_color};
        }}

        .streak-badge {{
            display: inline-flex;
            align-items: center;
            background: {accent_g};
            color: white;
            padding: 0.3rem 0.8rem;
            border-radius: 20px;
            font-weight: 600;
            font-size: 0.85rem;
            margin-right: 0.5rem;
        }}
        
        .countdown-container {{
            background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
            border-radius: 12px;
            padding: 1.5rem;
            text-align: center;
            color: white;
            box-shadow: 0 10px 25px rgba(0,0,0,0.3);
            margin-bottom: 1.5rem;
        }}
        
        .countdown-digits {{
            font-size: 2.5rem;
            font-weight: 700;
            color: #38bdf8;
            letter-spacing: 1px;
        }}
        
        /* Sidebar styling override */
        section[data-testid="stSidebar"] {{
            background-color: {theme == "Dark" and "#111827" or "#ffffff"} !important;
            border-right: 1px solid {border_color};
        }}

        /* Buttons and inputs */
        div.stButton > button:first-child {{
            background: {accent_g};
            color: white;
            border: none;
            border-radius: 8px;
            padding: 0.5rem 1.5rem;
            font-weight: 600;
            transition: all 0.3s ease;
        }}
        
        div.stButton > button:first-child:hover {{
            opacity: 0.9;
            transform: scale(1.02);
        }}
    </style>
    """, unsafe_allow_html=True)

# ----------------- PRODUCTIVITY CALCULATION -----------------

def calculate_diet_score(diet_log_df, targets):
    if diet_log_df.empty:
        return 50.0  # neutral default if no logs
    
    # Calculate daily totals
    total_cal = diet_log_df['calories'].sum()
    total_prot = diet_log_df['protein'].sum()
    total_carb = diet_log_df['carbs'].sum()
    total_fat = diet_log_df['fat'].sum()

    target_cal = targets['calorie']
    target_prot = targets['protein']
    target_carb = targets['carbs']
    target_fat = targets['fat']

    # 1. Calorie score (deviation penalty)
    cal_dev = abs(total_cal - target_cal) / target_cal if target_cal > 0 else 0
    cal_score = max(0.0, 100.0 - (cal_dev * 100.0))

    # 2. Protein score (underage penalty, excess is fine)
    prot_ratio = total_prot / target_prot if target_prot > 0 else 1.0
    prot_score = min(100.0, prot_ratio * 100.0)

    # 3. Carbs and fat score
    carb_dev = abs(total_carb - target_carb) / target_carb if target_carb > 0 else 0
    fat_dev = abs(total_fat - target_fat) / target_fat if target_fat > 0 else 0
    macro_dev = (carb_dev + fat_dev) / 2.0
    macro_score = max(0.0, 100.0 - (macro_dev * 100.0))

    # Diet Health Score out of 100
    diet_health_score = (cal_score * 0.4) + (prot_score * 0.4) + (macro_score * 0.2)
    return round(diet_health_score, 1)

def get_sleep_score_from_hours(hours):
    if hours < 6.0:
        return 40.0
    elif hours < 7.0:
        return 70.0
    elif hours < 8.0:
        return 90.0
    else:
        return 100.0

def update_daily_productivity(date_str):
    conn = get_connection()
    cursor = conn.cursor()

    # Get targets from user settings
    cursor.execute("SELECT calorie_target, protein_target, carbs_target, fat_target FROM users WHERE id = 1")
    row = cursor.fetchone()
    targets = {
        'calorie': row[0] if row else 2400.0,
        'protein': row[1] if row else 140.0,
        'carbs': row[2] if row else 280.0,
        'fat': row[3] if row else 70.0
    }

    # Fetch daily planner
    cursor.execute("SELECT * FROM daily_planner WHERE date = ?", (date_str,))
    planner_row = cursor.fetchone()
    
    if not planner_row:
        conn.close()
        return

    # Columns of daily_planner:
    # 0:date, 1:study_pl, 2:study_ac, 3:gym_pl, 4:gym_ac, 5:sleep_pl, 6:sleep_ac,
    # 7:family_pl, 8:family_ac, 9:leisure_pl, 10:leisure_ac, 11:revision_pl,
    # 12:revision_ac, 13:mock_pl, 14:mock_ac, 15:other_pl, 16:other_ac
    
    # Extract planned and actual
    study_pl, study_ac = planner_row[1], planner_row[2]
    gym_pl, gym_ac = planner_row[3], planner_row[4]
    sleep_pl, sleep_ac = planner_row[5], planner_row[6]
    family_pl, family_ac = planner_row[7], planner_row[8]
    revision_pl, revision_ac = planner_row[11], planner_row[12]
    
    # 1. Study Score (50%)
    if study_pl > 0:
        study_score = min(100.0, (study_ac / study_pl) * 100.0)
    else:
        study_score = 100.0 if study_ac >= 6.0 else (study_ac / 6.0) * 100.0

    # 2. Sleep Score (15%)
    # If sleep log exists, get sleep hours, else use planner sleep actual
    cursor.execute("SELECT total_hours FROM sleep_logs WHERE date = ?", (date_str,))
    sleep_log_row = cursor.fetchone()
    sleep_hours = sleep_log_row[0] if sleep_log_row else sleep_ac
    sleep_score = get_sleep_score_from_hours(sleep_hours)

    # 3. Gym Score (10%)
    # 100 if completed workout or rested as planned
    if gym_ac > 0:
        gym_score = 100.0
    elif gym_pl == 0:
        gym_score = 100.0  # Planned rest day
    else:
        gym_score = 0.0

    # 4. Diet Score (10%)
    # Fetch food logs for the date
    diet_df = pd.read_sql_query("SELECT calories, protein, carbs, fat FROM diet_logs WHERE date = ?", conn, params=(date_str,))
    diet_score = calculate_diet_score(diet_df, targets)

    # 5. Revision Score (10%)
    if revision_pl > 0:
        revision_score = min(100.0, (revision_ac / revision_pl) * 100.0)
    else:
        revision_score = 100.0 if revision_ac >= 1.0 else (revision_ac / 1.0) * 100.0

    # 6. Family Balance Score (5%)
    if family_pl > 0:
        family_score = min(100.0, (family_ac / family_pl) * 100.0)
    else:
        family_score = 100.0 if family_ac >= 1.0 else (family_ac / 1.0) * 100.0

    # Total Score
    total_score = (study_score * 0.50) + (sleep_score * 0.15) + (gym_score * 0.10) + (diet_score * 0.10) + (revision_score * 0.10) + (family_score * 0.05)
    total_score = round(total_score, 1)

    # Insert or Replace in database
    cursor.execute("""
    INSERT OR REPLACE INTO productivity_scores (date, study_score, sleep_score, gym_score, diet_score, revision_score, family_score, total_score)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (date_str, study_score, sleep_score, gym_score, diet_score, revision_score, family_score, total_score))
    
    conn.commit()
    conn.close()
    return total_score

# ----------------- STREAKS CALCULATION -----------------

def get_streaks():
    conn = get_connection()
    
    # 1. Study Streaks (actual hours > 0 in daily_planner)
    df_study = pd.read_sql_query("SELECT date, study_actual FROM daily_planner WHERE study_actual > 0 ORDER BY date", conn)
    study_streak = calculate_streak_for_dates(df_study['date'].tolist())

    # 2. Gym Streaks (gym_actual > 0 or workout logged in workouts table)
    df_gym_pl = pd.read_sql_query("SELECT DISTINCT date FROM daily_planner WHERE gym_actual > 0", conn)
    df_gym_wk = pd.read_sql_query("SELECT DISTINCT date FROM workouts", conn)
    gym_dates = sorted(list(set(df_gym_pl['date'].tolist() + df_gym_wk['date'].tolist())))
    gym_streak = calculate_streak_for_dates(gym_dates, allow_rest_days=True)

    # 3. Sleep Streaks (sleep hours >= 6 hrs)
    df_sleep = pd.read_sql_query("SELECT date FROM sleep_logs WHERE total_hours >= 6.0 ORDER BY date", conn)
    sleep_streak = calculate_streak_for_dates(df_sleep['date'].tolist())

    conn.close()
    return {
        'study': study_streak,
        'gym': gym_streak,
        'sleep': sleep_streak
    }

def calculate_streak_for_dates(date_strings, allow_rest_days=False):
    if not date_strings:
        return {'current': 0, 'longest': 0}
        
    dates = sorted([datetime.strptime(d, "%Y-%m-%d").date() for d in date_strings])
    
    current_streak = 0
    longest_streak = 0
    
    if not dates:
        return {'current': 0, 'longest': 0}

    # Find longest streak
    temp_streak = 1
    max_streak = 1
    
    for i in range(1, len(dates)):
        diff = (dates[i] - dates[i-1]).days
        
        # If consecutive
        if diff == 1:
            temp_streak += 1
        elif diff > 1:
            # If rest days allowed in gym tracker, a gap of 2 days is allowed (e.g. gym every alternate day)
            if allow_rest_days and diff <= 2:
                temp_streak += 1
            else:
                max_streak = max(max_streak, temp_streak)
                temp_streak = 1
                
    max_streak = max(max_streak, temp_streak)
    
    # Calculate current streak ending today or yesterday
    today = datetime.now().date()
    yesterday = today - timedelta(days=1)
    
    current_streak = 0
    if today in dates or yesterday in dates:
        # Trace back
        current_streak = 1
        check_date = today if today in dates else yesterday
        while True:
            prev_date = check_date - timedelta(days=1)
            if prev_date in dates:
                current_streak += 1
                check_date = prev_date
            elif allow_rest_days and (check_date - timedelta(days=2)) in dates:
                current_streak += 1
                check_date = check_date - timedelta(days=2)
            else:
                break
                
    return {'current': current_streak, 'longest': max_streak}

# ----------------- INSIGHTS ENGINE -----------------

def generate_insights():
    conn = get_connection()
    cursor = conn.cursor()
    insights = []
    
    # 1. Study completion insights
    cursor.execute("SELECT subject, AVG(completion_pct) FROM chapters GROUP BY subject")
    subjects_prog = cursor.fetchall()
    
    # Find DT progress
    dt_prog = next((val[1] for val in subjects_prog if val[0] == 'DT'), 0)
    insights.append(f"You have completed {dt_prog:.1f}% of the DT (Direct Tax) syllabus.")

    # Find AFM progress
    afm_prog = next((val[1] for val in subjects_prog if val[0] == 'AFM'), 0)
    fr_prog = next((val[1] for val in subjects_prog if val[0] == 'FR'), 0)
    
    if afm_prog < fr_prog - 10:
        insights.append(f"AFM syllabus completion ({afm_prog:.1f}%) is lagging behind FR ({fr_prog:.1f}%) by {(fr_prog - afm_prog):.1f}%. Focus on AFM!")
    else:
        insights.append(f"AFM completion is steady at {afm_prog:.1f}%. Keep it up!")

    # 2. Daily Study Target Insight
    today_str = datetime.now().strftime("%Y-%m-%d")
    cursor.execute("SELECT study_plan, study_actual FROM daily_planner WHERE date = ?", (today_str,))
    today_plan = cursor.fetchone()
    if today_plan and today_plan[0] > 0:
        pct = (today_plan[1] / today_plan[0]) * 100
        insights.append(f"You studied {today_plan[1]:.1f} hrs today and achieved {pct:.0f}% of your planned target.")
    else:
        insights.append("Log your planned vs actual study hours in the planner to see daily variance insights.")

    # 3. Sleep Average Insight
    cursor.execute("SELECT AVG(total_hours) FROM sleep_logs WHERE date >= date('now', '-7 days')")
    avg_sleep_week = cursor.fetchone()[0] or 0.0
    cursor.execute("SELECT total_hours FROM sleep_logs WHERE date = ?", (today_str,))
    today_sleep = cursor.fetchone()
    
    if today_sleep and today_sleep[0] < avg_sleep_week - 0.5:
        insights.append(f"Sleep dropped to {today_sleep[0]:.1f} hrs today (below your weekly average of {avg_sleep_week:.1f} hrs). Prioritize rest tonight.")
    elif avg_sleep_week > 0:
        insights.append(f"Your weekly sleep average is {avg_sleep_week:.1f} hours, keeping your recovery score stable.")

    # 4. Gym Insight
    cursor.execute("SELECT COUNT(*) FROM workouts WHERE date >= date('now', '-30 days')")
    workout_count_month = cursor.fetchone()[0] or 0
    cursor.execute("SELECT COUNT(*) FROM workouts WHERE date >= date('now', '-60 days') AND date < date('now', '-30 days')")
    workout_count_prev = cursor.fetchone()[0] or 0
    
    if workout_count_month > workout_count_prev:
        improvement = ((workout_count_month - workout_count_prev) / max(1, workout_count_prev)) * 100
        insights.append(f"Gym consistency improved by {improvement:.0f}% this month compared to last month!")
    else:
        insights.append(f"You have logged {workout_count_month} workouts in the past 30 days. Maintain your routine!")

    # 5. Diet Benchmark Insight
    cursor.execute("SELECT calorie_target FROM users WHERE id = 1")
    user_cal = cursor.fetchone()[0] or 2400.0
    try:
        # Query Kaggle benchmark data to compare
        cursor.execute("SELECT COUNT(*) FROM diet_benchmarks WHERE Daily_Calorie_Consumed <= ? AND Health_Status = 'Healthy'", (user_cal + 200,))
        matching_count = cursor.fetchone()[0] or 0
        insights.append(f"Your calorie target matches {matching_count} healthy profiles in our benchmark database.")
    except Exception:
        pass

    conn.close()
    return insights

# ----------------- COUNTDOWN TIMER -----------------

def get_countdown():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT exam_date FROM users WHERE id = 1")
    row = cursor.fetchone()
    exam_date_str = row[0] if row else "2026-11-01"
    conn.close()

    try:
        exam_datetime = datetime.strptime(exam_date_str, "%Y-%m-%d")
    except ValueError:
        exam_datetime = datetime(2026, 11, 1)

    now = datetime.now()
    delta = exam_datetime - now

    if delta.total_seconds() <= 0:
        return "Exams have started/finished!", 0
    else:
        days = delta.days
        hours = delta.seconds // 3600
        minutes = (delta.seconds % 3600) // 60
        return f"{days}d {hours}h {minutes}m", days

# ----------------- REPORT GENERATION -----------------

def generate_pdf_report(date_range_label, date_str_or_start, end_date_str=None):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    
    # Title
    pdf.set_font("Helvetica", style="B", size=18)
    pdf.cell(200, 10, txt="Fit-Nerd: CA Final Life Management Report", ln=1, align="C")
    pdf.set_font("Helvetica", style="I", size=10)
    pdf.cell(200, 10, txt=f"Report Level: {date_range_label} | Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M')}", ln=1, align="C")
    pdf.ln(10)
    
    conn = get_connection()
    cursor = conn.cursor()

    # Determine date query
    if end_date_str:
        query_condition = "date BETWEEN ? AND ?"
        params = (date_str_or_start, end_date_str)
    else:
        query_condition = "date = ?"
        params = (date_str_or_start,)

    # 1. Summary Metrics
    pdf.set_font("Helvetica", style="B", size=14)
    pdf.cell(200, 10, txt="1. Productivity & Summary Scores", ln=1)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(3)

    scores_df = pd.read_sql_query(f"SELECT * FROM productivity_scores WHERE {query_condition}", conn, params=params)
    planner_df = pd.read_sql_query(f"SELECT * FROM daily_planner WHERE {query_condition}", conn, params=params)
    
    if not scores_df.empty:
        avg_score = scores_df['total_score'].mean()
        pdf.set_font("Helvetica", size=11)
        pdf.cell(200, 8, txt=f"Average Productivity Score: {avg_score:.1f} / 100", ln=1)
        pdf.cell(200, 8, txt=f"Study Score Component: {scores_df['study_score'].mean():.1f}%", ln=1)
        pdf.cell(200, 8, txt=f"Sleep Score Component: {scores_df['sleep_score'].mean():.1f}%", ln=1)
        pdf.cell(200, 8, txt=f"Gym Score Component: {scores_df['gym_score'].mean():.1f}%", ln=1)
        pdf.cell(200, 8, txt=f"Diet Score Component: {scores_df['diet_score'].mean():.1f}%", ln=1)
    else:
        pdf.set_font("Helvetica", style="I", size=11)
        pdf.cell(200, 8, txt="No productivity score records found for this period.", ln=1)
    pdf.ln(5)

    # 2. Study Tracker
    pdf.set_font("Helvetica", style="B", size=14)
    pdf.cell(200, 10, txt="2. Study & Chapters Progress", ln=1)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(3)
    pdf.set_font("Helvetica", size=11)

    if not planner_df.empty:
        total_study = planner_df['study_actual'].sum()
        total_study_pl = planner_df['study_plan'].sum()
        total_rev = planner_df['revision_actual'].sum()
        pdf.cell(200, 8, txt=f"Total Study Hours Invested: {total_study:.1f} hrs (Planned: {total_study_pl:.1f} hrs)", ln=1)
        pdf.cell(200, 8, txt=f"Total Revision Hours: {total_rev:.1f} hrs", ln=1)
    
    # Subject-wise completion
    df_ch = pd.read_sql_query("SELECT subject, AVG(completion_pct) as avg_comp FROM chapters GROUP BY subject", conn)
    pdf.ln(2)
    pdf.set_font("Helvetica", style="B", size=11)
    pdf.cell(100, 8, txt="Subject", border=1)
    pdf.cell(100, 8, txt="Completion %", border=1, ln=1)
    pdf.set_font("Helvetica", size=11)
    for _, row in df_ch.iterrows():
        pdf.cell(100, 8, txt=str(row['subject']), border=1)
        pdf.cell(100, 8, txt=f"{row['avg_comp']:.1f}%", border=1, ln=1)
    pdf.ln(5)

    # 3. Gym Summary
    pdf.set_font("Helvetica", style="B", size=14)
    pdf.cell(200, 10, txt="3. Gym & Training Summary", ln=1)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(3)
    pdf.set_font("Helvetica", size=11)
    
    workouts_df = pd.read_sql_query(f"SELECT workout_type, exercise_name, sets, reps, weight, duration FROM workouts WHERE {query_condition}", conn, params=params)
    if not workouts_df.empty:
        pdf.cell(200, 8, txt=f"Total Workouts Logged: {workouts_df.shape[0]} exercises", ln=1)
        # Workout type distribution
        counts = workouts_df['workout_type'].value_counts()
        for k, v in counts.items():
            pdf.cell(200, 8, txt=f"- {k}: {v} times logged", ln=1)
    else:
        pdf.cell(200, 8, txt="No workout logs found for this period.", ln=1)
    pdf.ln(5)

    # 4. Diet & Nutrition Analysis
    pdf.set_font("Helvetica", style="B", size=14)
    pdf.cell(200, 10, txt="4. Diet & Macros", ln=1)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(3)
    pdf.set_font("Helvetica", size=11)

    diet_logs_df = pd.read_sql_query(f"SELECT calories, protein, carbs, fat FROM diet_logs WHERE {query_condition}", conn, params=params)
    if not diet_logs_df.empty:
        total_days = len(diet_logs_df['calories'])
        pdf.cell(200, 8, txt=f"Average Daily Calorie Intake: {diet_logs_df['calories'].mean():.1f} kcal", ln=1)
        pdf.cell(200, 8, txt=f"Average Daily Protein Intake: {diet_logs_df['protein'].mean():.1f} g", ln=1)
        pdf.cell(200, 8, txt=f"Average Daily Carbs Intake: {diet_logs_df['carbs'].mean():.1f} g", ln=1)
        pdf.cell(200, 8, txt=f"Average Daily Fat Intake: {diet_logs_df['fat'].mean():.1f} g", ln=1)
    else:
        pdf.cell(200, 8, txt="No nutrition logs found for this period.", ln=1)
    pdf.ln(5)

    # 5. Sleep Analysis
    pdf.set_font("Helvetica", style="B", size=14)
    pdf.cell(200, 10, txt="5. Sleep & Recovery", ln=1)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(3)
    pdf.set_font("Helvetica", size=11)

    sleep_logs_df = pd.read_sql_query(f"SELECT total_hours, sleep_quality FROM sleep_logs WHERE {query_condition}", conn, params=params)
    if not sleep_logs_df.empty:
        pdf.cell(200, 8, txt=f"Average Sleep Duration: {sleep_logs_df['total_hours'].mean():.1f} hours", ln=1)
        # Quality counts
        qual_counts = sleep_logs_df['sleep_quality'].value_counts()
        quality_str = ", ".join([f"{k}: {v} days" for k, v in qual_counts.items()])
        pdf.cell(200, 8, txt=f"Quality Breakdown: {quality_str}", ln=1)
    else:
        pdf.cell(200, 8, txt="No sleep logs found for this period.", ln=1)

    conn.close()
    
    # Return string output of PDF
    return pdf.output()

def generate_excel_report(date_range_label, date_str_or_start, end_date_str=None):
    conn = get_connection()
    
    if end_date_str:
        query_condition = "date BETWEEN ? AND ?"
        params = (date_str_or_start, end_date_str)
    else:
        query_condition = "date = ?"
        params = (date_str_or_start,)

    # Load dataframes
    planner_df = pd.read_sql_query(f"SELECT * FROM daily_planner WHERE {query_condition}", conn, params=params)
    scores_df = pd.read_sql_query(f"SELECT * FROM productivity_scores WHERE {query_condition}", conn, params=params)
    workouts_df = pd.read_sql_query(f"SELECT * FROM workouts WHERE {query_condition}", conn, params=params)
    diet_df = pd.read_sql_query(f"SELECT * FROM diet_logs WHERE {query_condition}", conn, params=params)
    sleep_df = pd.read_sql_query(f"SELECT * FROM sleep_logs WHERE {query_condition}", conn, params=params)
    chapters_df = pd.read_sql_query("SELECT subject, chapter_num, chapter_name, weightage, est_hours, completion_pct, status FROM chapters", conn)

    file_name = f"FitNerd_Report_{date_range_label}.xlsx"
    file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), file_name)

    with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
        scores_df.to_excel(writer, sheet_name='Productivity & Scores', index=False)
        planner_df.to_excel(writer, sheet_name='Daily Planner Logs', index=False)
        chapters_df.to_excel(writer, sheet_name='CA Final Syllabus Progress', index=False)
        workouts_df.to_excel(writer, sheet_name='Gym Tracker Logs', index=False)
        diet_df.to_excel(writer, sheet_name='Diet Tracker Logs', index=False)
        sleep_df.to_excel(writer, sheet_name='Sleep Tracker Logs', index=False)

    conn.close()
    return file_path
