import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
from database import get_connection
import utils

def show_diet_tracker():
    st.markdown('<div class="main-header">Indian Diet & Nutrition Tracker</div>', unsafe_allow_html=True)
    
    conn = get_connection()
    cursor = conn.cursor()
    
    # ----------------- DATA LOADING & TARGETS -----------------
    
    # Load user targets
    cursor.execute("SELECT calorie_target, protein_target, carbs_target, fat_target, weight FROM users WHERE id = 1")
    user_row = cursor.fetchone()
    weight = user_row[4] if user_row else 72.0
    targets = {
        'calorie': user_row[0] if user_row else 2400.0,
        'protein': user_row[1] if user_row else 140.0,
        'carbs': user_row[2] if user_row else 280.0,
        'fat': user_row[3] if user_row else 70.0
    }

    # Selected log date
    log_date = st.date_input("Date", datetime.now())
    log_date_str = log_date.strftime("%Y-%m-%d")

    # Fetch daily diet logs
    df_diet_logs = pd.read_sql_query("SELECT * FROM diet_logs WHERE date = ?", conn, params=(log_date_str,))
    
    # Daily Totals
    total_cal = df_diet_logs['calories'].sum()
    total_prot = df_diet_logs['protein'].sum()
    total_carb = df_diet_logs['carbs'].sum()
    total_fat = df_diet_logs['fat'].sum()
    
    # Calculate Diet Health Score
    health_score = utils.calculate_diet_score(df_diet_logs, targets)

    # KPI Row
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Calories Consumed</div>
            <div class="metric-val">{total_cal:.0f} kcal</div>
            <div class="metric-desc">Target: {targets['calorie']:.0f} kcal</div>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Protein Intake</div>
            <div class="metric-val">{total_prot:.1f} g</div>
            <div class="metric-desc">Target: {targets['protein']:.1f} g</div>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Macros (Carbs/Fat)</div>
            <div class="metric-val" style="font-size: 1.25rem; padding-top: 0.4rem;">{total_carb:.0f}g C / {total_fat:.0f}g F</div>
            <div class="metric-desc">Targets: {targets['carbs']:.0f}g / {targets['fat']:.0f}g</div>
        </div>
        """, unsafe_allow_html=True)
    with col4:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Daily Diet Health Score</div>
            <div class="metric-val">⭐ {health_score:.0f} / 100</div>
            <div class="metric-desc">Consistency metrics rating</div>
        </div>
        """, unsafe_allow_html=True)

    # ----------------- TRACKER TABS -----------------
    tab_log, tab_history, tab_benchmarks = st.tabs(["🍽️ Log Meals", "📜 Daily Food Log", "📊 Benchmark Comparison"])
    
    with tab_log:
        st.markdown('<div class="section-header">Log What You Ate</div>', unsafe_allow_html=True)
        
        # Load Food Master
        df_food_master = pd.read_sql_query("SELECT * FROM food_master", conn)
        
        meal_types = ["Breakfast", "Lunch", "Snacks", "Dinner"]
        sel_meal = st.selectbox("Meal Category", meal_types)
        
        log_type = st.radio("Log Source", ["Choose from Master list", "Add Custom Item"])
        
        if log_type == "Choose from Master list":
            # Filter food master by category if possible, or just list all
            food_cats = df_food_master['category'].unique().tolist()
            # Map Meal selection to Food Master Category
            master_cat_filter = "Breakfast" if sel_meal == "Breakfast" else ("Snacks" if sel_meal == "Snacks" else "Lunch/Dinner")
            
            df_filtered_foods = df_food_master[df_food_master['category'] == master_cat_filter]
            if df_filtered_foods.empty:
                df_filtered_foods = df_food_master
                
            food_options = {row['item_name']: row['id'] for _, row in df_filtered_foods.iterrows()}
            sel_food_name = st.selectbox("Select Food Item", list(food_options.keys()))
            
            # Show nutritional values for selection
            food_row = df_filtered_foods[df_filtered_foods['item_name'] == sel_food_name].iloc[0]
            st.info(f"Nutrition per serving: {food_row['calories']} kcal | P: {food_row['protein']}g | C: {food_row['carbs']}g | F: {food_row['fat']}g")
            
            quantity = st.number_input("Servings / Quantity Multiplier", min_value=0.1, max_value=10.0, value=1.0, step=0.25)
            
            final_name = sel_food_name
            final_cal = food_row['calories'] * quantity
            final_prot = food_row['protein'] * quantity
            final_carb = food_row['carbs'] * quantity
            final_fat = food_row['fat'] * quantity
            
        else:
            final_name = st.text_input("Food Item Name", placeholder="e.g. Whey Shake + Banana")
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                final_cal = st.number_input("Calories (kcal)", min_value=0.0, value=150.0)
            with c2:
                final_prot = st.number_input("Protein (g)", min_value=0.0, value=10.0)
            with c3:
                final_carb = st.number_input("Carbohydrates (g)", min_value=0.0, value=20.0)
            with c4:
                final_fat = st.number_input("Fat (g)", min_value=0.0, value=5.0)
            quantity = 1.0

        if st.button("Log Food Item"):
            if not final_name:
                st.error("Please enter a food name.")
            else:
                # Insert into database
                cursor.execute("""
                INSERT INTO diet_logs (date, food_name, meal_type, calories, protein, carbs, fat, quantity)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (log_date_str, final_name, sel_meal, final_cal, final_prot, final_carb, final_fat, quantity))
                
                # Check planner entry, update diet actuals if needed (we update productivity below)
                cursor.execute("SELECT COUNT(*) FROM daily_planner WHERE date = ?", (log_date_str,))
                if cursor.fetchone()[0] == 0:
                    cursor.execute("INSERT INTO daily_planner (date) VALUES (?)", (log_date_str,))
                
                conn.commit()
                
                # Update productivity score
                utils.update_daily_productivity(log_date_str)
                
                st.success(f"Logged {quantity} serving(s) of {final_name} in {sel_meal}!")
                st.rerun()

    with tab_history:
        st.markdown(f'<div class="section-header">Logged Foods on {log_date_str}</div>', unsafe_allow_html=True)
        
        if not df_diet_logs.empty:
            # Display items
            display_df = df_diet_logs.copy().rename(columns={
                'id': 'ID',
                'food_name': 'Food Item',
                'meal_type': 'Meal',
                'calories': 'Calories (kcal)',
                'protein': 'Protein (g)',
                'carbs': 'Carbs (g)',
                'fat': 'Fat (g)',
                'quantity': 'Servings'
            })
            
            for index, row in display_df.iterrows():
                mc1, mc2, mc3 = st.columns([1, 4, 1])
                with mc1:
                    st.write(f"**{row['Meal']}**")
                with mc2:
                    st.write(f"{row['Food Item']} ({row['Servings']} servings): {row['Calories (kcal)']:.0f} kcal | P: {row['Protein (g)']:.1f}g | C: {row['Carbs (g)']:.1f}g | F: {row['Fat (g)']:.1f}g")
                with mc3:
                    if st.button("Delete", key=f"del_{row['ID']}"):
                        cursor.execute("DELETE FROM diet_logs WHERE id = ?", (int(row['ID']),))
                        conn.commit()
                        utils.update_daily_productivity(log_date_str)
                        st.rerun()
            
            st.write("---")
            # Draw charts for today's macros
            st.subheader("Today's Macronutrient Split")
            
            macro_names = ['Protein', 'Carbohydrates', 'Fats']
            macro_values = [total_prot * 4.0, total_carb * 4.0, total_fat * 9.0]  # calorie contributions
            
            fig_macros = px.pie(
                names=macro_names,
                values=macro_values,
                color=macro_names,
                color_discrete_sequence=['#4fc3f7', '#ffb74d', '#ff7043'],
                title="Daily Calorie Contribution from Macros"
            )
            fig_macros.update_layout(height=280)
            st.plotly_chart(fig_macros, use_container_width=True)
        else:
            st.info("No meals logged for this date. Enter them in the 'Log Meals' tab!")

    with tab_benchmarks:
        st.markdown('<div class="section-header">Dietary Benchmark Comparison</div>', unsafe_allow_html=True)
        st.write("This compares your daily nutrition targets and weight against a dataset of **6,000 healthy diet profiles**.")
        
        try:
            # Load benchmarks from SQLite
            df_bench = pd.read_sql_query("SELECT Weight_kg, Daily_Calorie_Consumed, Protein_Intake_g, Health_Status FROM diet_benchmarks", conn)
            
            if not df_bench.empty:
                # Find profiles close to the user's weight (e.g. +/- 5 kgs)
                weight_min = weight - 5.0
                weight_max = weight + 5.0
                df_similar = df_bench[(df_bench['Weight_kg'] >= weight_min) & (df_bench['Weight_kg'] <= weight_max)]
                
                st.subheader(f"Healthy Calorie Distributions for Weight {weight_min:.0f} - {weight_max:.0f} kgs")
                
                # Plotly boxplot or histogram of calorie consumptions
                fig_bench = px.histogram(
                    df_similar,
                    x='Daily_Calorie_Consumed',
                    color='Health_Status',
                    labels={'Daily_Calorie_Consumed': 'Daily Calories (kcal)'},
                    title="Calorie Intake of Benchmark Profiles",
                    color_discrete_map={'Healthy': '#81c784', 'Overweight': '#ffb74d', 'Obese': '#e57373'}
                )
                
                # Add vertical line for user target
                fig_bench.add_vline(x=targets['calorie'], line_dash="dash", line_color="blue", annotation_text="Your Target")
                if total_cal > 0:
                    fig_bench.add_vline(x=total_cal, line_dash="solid", line_color="red", annotation_text="Your Actual Today")
                    
                st.plotly_chart(fig_bench, use_container_width=True)
                
                # Summary stat
                healthy_similar = df_similar[df_similar['Health_Status'] == 'Healthy']
                if not healthy_similar.empty:
                    avg_healthy_cal = healthy_similar['Daily_Calorie_Consumed'].mean()
                    avg_healthy_prot = healthy_similar['Protein_Intake_g'].mean()
                    
                    st.write(f"💡 **Insight:** Out of {df_similar.shape[0]} profiles in your weight range, **{healthy_similar.shape[0]}** are categorized as **Healthy**.")
                    st.write(f"- Their average calorie consumption is **{avg_healthy_cal:.0f} kcal** (Your target: **{targets['calorie']:.0f} kcal**).")
                    st.write(f"- Their average protein intake is **{avg_healthy_prot:.1f} g** (Your target: **{targets['protein']:.1f} g**).")
            else:
                st.info("Kaggle diet benchmarks are not loaded. Run database setup to load benchmarks.")
        except Exception as e:
            st.error("Error loading benchmark comparison: " + str(e))
            
    conn.close()
