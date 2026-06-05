import streamlit as st
import pandas as pd
import os
from datetime import datetime, timedelta
from database import get_connection, DB_PATH, sync_db_to_excel
import utils

def show_reports():
    st.markdown('<div class="main-header">Report Center & Database Settings</div>', unsafe_allow_html=True)
    
    conn = get_connection()
    
    # ----------------- TABS -----------------
    tab_gen, tab_backup = st.tabs(["📊 Generate Reports", "⚙️ Database Backup & Restore"])
    
    with tab_gen:
        st.markdown('<div class="section-header">Select Report Scope</div>', unsafe_allow_html=True)
        
        rep_scope = st.radio("Report Type", ["Daily Report", "Weekly Report", "Monthly Report"])
        
        # Date Selections
        if rep_scope == "Daily Report":
            rep_date = st.date_input("Select Date", datetime.now())
            date_label = rep_date.strftime("%Y-%m-%d")
            start_date_str = date_label
            end_date_str = None
            
        elif rep_scope == "Weekly Report":
            today = datetime.now()
            mon = today - timedelta(days=today.weekday())
            rep_week = st.date_input("Select Monday of the Week", mon)
            # Find Sunday
            sun = rep_week + timedelta(days=6)
            date_label = f"Week_of_{rep_week.strftime('%Y-%m-%d')}"
            start_date_str = rep_week.strftime("%Y-%m-%d")
            end_date_str = sun.strftime("%Y-%m-%d")
            st.info(f"Report Period: {start_date_str} to {end_date_str}")
            
        else:  # Monthly
            today = datetime.now()
            year_val = st.number_input("Year", min_value=2020, max_value=2100, value=today.year)
            month_val = st.number_input("Month (1-12)", min_value=1, max_value=12, value=today.month)
            
            # Start and End of month
            start_date = datetime(year_val, month_val, 1)
            if month_val == 12:
                end_date = datetime(year_val + 1, 1, 1) - timedelta(days=1)
            else:
                end_date = datetime(year_val, month_val + 1, 1) - timedelta(days=1)
                
            date_label = f"Month_{year_val}_{month_val:02d}"
            start_date_str = start_date.strftime("%Y-%m-%d")
            end_date_str = end_date.strftime("%Y-%m-%d")
            st.info(f"Report Period: {start_date_str} to {end_date_str}")

        # Preview of Report data
        st.write("---")
        st.subheader("Data Preview for Selected Period")
        
        # Load tables
        if end_date_str:
            q_cond = "date BETWEEN ? AND ?"
            params = (start_date_str, end_date_str)
        else:
            q_cond = "date = ?"
            params = (start_date_str,)
            
        df_planner = pd.read_sql_query(f"SELECT * FROM daily_planner WHERE {q_cond}", conn, params=params)
        df_scores = pd.read_sql_query(f"SELECT * FROM productivity_scores WHERE {q_cond}", conn, params=params)
        
        if not df_scores.empty:
            avg_prod = df_scores['total_score'].mean()
            st.metric("Average Productivity Score", f"{avg_prod:.1f} / 100")
            
            st.subheader("Daily Productivity Breakdowns")
            st.dataframe(df_scores, use_container_width=True, hide_index=True)
            
            st.subheader("Time Logs (Daily Planner)")
            st.dataframe(df_planner, use_container_width=True, hide_index=True)
            
            # Report Generation Actions
            st.write("---")
            st.subheader("Export Report Options")
            
            # PDF Generation
            try:
                pdf_bytes = utils.generate_pdf_report(rep_scope, start_date_str, end_date_str)
                st.download_button(
                    label="Download Report as PDF",
                    data=pdf_bytes,
                    file_name=f"FitNerd_Report_{date_label}.pdf",
                    mime="application/pdf"
                )
            except Exception as e:
                st.error("Error creating PDF Report: " + str(e))
                
            # Excel Generation
            try:
                excel_file_path = utils.generate_excel_report(date_label, start_date_str, end_date_str)
                # Read file bytes to serve as download
                with open(excel_file_path, "rb") as f:
                    excel_bytes = f.read()
                    
                st.download_button(
                    label="Download Report as Excel (.xlsx)",
                    data=excel_bytes,
                    file_name=f"FitNerd_Report_{date_label}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )
                # Cleanup excel temp file after offering for download
                try:
                    os.remove(excel_file_path)
                except Exception:
                    pass
            except Exception as e:
                st.error("Error creating Excel Report: " + str(e))
        else:
            st.warning("No data logged for the selected period. Enter planners, studies, sleep, workouts, or diet logs first.")

    with tab_backup:
        st.markdown('<div class="section-header">Database Backup & Restore Settings</div>', unsafe_allow_html=True)
        st.write("Keep your CA Final study and life logs safe! Backup your database by downloading it, or restore from a previous file.")
        
        st.subheader("1. Download Backup of Database")
        
        # Read the SQLite DB file bytes
        if os.path.exists(DB_PATH):
            try:
                with open(DB_PATH, "rb") as f:
                    db_bytes = f.read()
                    
                st.download_button(
                    label="Backup Database (Download fit_nerd.db)",
                    data=db_bytes,
                    file_name=f"fit_nerd_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db",
                    mime="application/x-sqlite3"
                )
                st.success("Click the button above to download a snapshot of your database.")
            except Exception as e:
                st.error("Error reading database file: " + str(e))
        else:
            st.error("Database file not found!")
            
        st.write("---")
        st.subheader("2. Restore Database from File Upload")
        st.warning("⚠️ Restoring a database file will overwrite all current logs and settings. This action is irreversible!")
        
        uploaded_db = st.file_uploader("Upload your backup .db file", type=["db"])
        
        if uploaded_db is not None:
            if st.button("Confirm Overwrite & Restore"):
                try:
                    # Close the current database connection if open
                    conn.close()
                    
                    # Write uploaded bytes to DB_PATH
                    with open(DB_PATH, "wb") as f:
                        f.write(uploaded_db.read())
                        
                    # Sync database back to Excel immediately after overwrite
                    sync_db_to_excel()
                    
                    st.success("Database restored successfully! Reloading...")
                    st.rerun()
                except Exception as e:
                    st.error("Failed to restore database: " + str(e))
                    
    conn.close()
