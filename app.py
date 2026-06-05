import streamlit as st
import sqlite3
import os
from datetime import datetime
import utils
import database
from dashboard import show_dashboard
from study_tracker import show_study_tracker
from gym_tracker import show_gym_tracker
from diet_tracker import show_diet_tracker
from sleep_tracker import show_sleep_tracker
from reports import show_reports

# Initialize database on application startup
database.init_db()

# Page configuration
st.set_page_config(
    page_title="Fit-Nerd: CA Final Operating System",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Fetch user details for theme and profile
conn = database.get_connection()
cursor = conn.cursor()
cursor.execute("SELECT theme, name, weight, calorie_target, protein_target, carbs_target, fat_target, exam_date FROM users WHERE id = 1")
user_row = cursor.fetchone()
if not user_row:
    # Fail-safe default
    theme = "Dark"
    user_name = "CA Student"
    user_weight = 72.0
    calorie_target = 2400.0
    protein_target = 140.0
    carbs_target = 280.0
    fat_target = 70.0
    exam_date_str = "2026-11-01"
else:
    theme, user_name, user_weight, calorie_target, protein_target, carbs_target, fat_target, exam_date_str = user_row
conn.close()

# Inject styling based on theme
utils.inject_custom_css()

# ----------------- SIDEBAR HEADER & PROFILE CONFIG -----------------

st.sidebar.markdown(f"## Fit-Nerd")
st.sidebar.markdown(f"**CA Final Personal OS**")
st.sidebar.markdown(f"Welcome, **{user_name}**! 🎓")

# Expandable Profile & Targets Editor
with st.sidebar.expander("👤 Profile & Daily Targets"):
    new_name = st.text_input("Name", user_name)
    new_weight = st.number_input("Weight (kg)", min_value=30.0, max_value=200.0, value=float(user_weight), step=0.5)
    
    st.markdown("---")
    st.markdown("**Daily Nutrition Targets:**")
    new_cal = st.number_input("Calorie Target (kcal)", min_value=1000.0, max_value=6000.0, value=float(calorie_target), step=50.0)
    new_prot = st.number_input("Protein Target (g)", min_value=30.0, max_value=300.0, value=float(protein_target), step=5.0)
    new_carb = st.number_input("Carbs Target (g)", min_value=50.0, max_value=600.0, value=float(carbs_target), step=5.0)
    new_fat = st.number_input("Fat Target (g)", min_value=10.0, max_value=200.0, value=float(fat_target), step=5.0)
    
    st.markdown("---")
    try:
        current_exam_date = datetime.strptime(exam_date_str, "%Y-%m-%d")
    except ValueError:
        current_exam_date = datetime(2026, 11, 1)
    new_exam = st.date_input("ICAI Exam Date", current_exam_date)
    
    if st.button("Save Profile & Targets"):
        conn = database.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
        UPDATE users 
        SET name = ?, weight = ?, calorie_target = ?, protein_target = ?, carbs_target = ?, fat_target = ?, exam_date = ?
        WHERE id = 1
        """, (new_name, new_weight, new_cal, new_prot, new_carb, new_fat, new_exam.strftime("%Y-%m-%d")))
        conn.commit()
        conn.close()
        st.success("Profile updated! Re-calculating...")
        st.rerun()

# ----------------- THEME TOGGLE -----------------

st.sidebar.markdown("---")
theme_toggle = st.sidebar.toggle("Light Mode Theme", value=(theme == "Light"))
new_theme = "Light" if theme_toggle else "Dark"

if new_theme != theme:
    conn = database.get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET theme = ? WHERE id = 1", (new_theme,))
    conn.commit()
    conn.close()
    st.rerun()

# ----------------- SIDEBAR ROUTING -----------------

st.sidebar.markdown("---")
menu_options = [
    "🏠 Dashboard Home", 
    "📚 Study & Chapter Tracker", 
    "🏋️ Gym & Fitness Tracker", 
    "🍽️ Diet & Nutrition Tracker", 
    "🛌 Sleep & Recovery Tracker",
    "📊 Report Center & Settings"
]
choice = st.sidebar.radio("Navigation Menu", menu_options)

st.sidebar.markdown("---")
# Quick Streak indicator in sidebar
streaks = utils.get_streaks()
st.sidebar.markdown(f"🔥 **Study Streak:** `{streaks['study']['current']}` days")
st.sidebar.markdown(f"🏋️ **Gym Consistency:** `{streaks['gym']['current']}` days")
st.sidebar.markdown(f"🛌 **Sleep Streak:** `{streaks['sleep']['current']}` days")

# Render selected page
if choice == "🏠 Dashboard Home":
    show_dashboard()
elif choice == "📚 Study & Chapter Tracker":
    show_study_tracker()
elif choice == "🏋️ Gym & Fitness Tracker":
    show_gym_tracker()
elif choice == "🍽️ Diet & Nutrition Tracker":
    show_diet_tracker()
elif choice == "🛌 Sleep & Recovery Tracker":
    show_sleep_tracker()
elif choice == "📊 Report Center & Settings":
    show_reports()
