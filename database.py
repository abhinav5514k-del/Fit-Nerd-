import sqlite3
import os
import pandas as pd

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fit_nerd.db")
EXCEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fit_nerd_data.xlsx")

_last_excel_load_time = 0.0

class ExcelSyncConnection(sqlite3.Connection):
    def commit(self):
        super().commit()
        sync_db_to_excel()

def get_connection():
    return sqlite3.connect(DB_PATH, factory=ExcelSyncConnection)

def sync_db_to_excel():
    global _last_excel_load_time
    tables = [
        "users",
        "daily_planner",
        "chapters",
        "study_logs",
        "workouts",
        "food_master",
        "diet_logs",
        "sleep_logs",
        "productivity_scores"
    ]
    # Use standard connection to prevent commit trigger recursion
    conn = sqlite3.connect(DB_PATH)
    try:
        with pd.ExcelWriter(EXCEL_PATH, engine='openpyxl') as writer:
            for table in tables:
                df = pd.read_sql_query(f"SELECT * FROM {table}", conn)
                df.to_excel(writer, sheet_name=table, index=False)
        _last_excel_load_time = os.path.getmtime(EXCEL_PATH)
        print(f"Synced database to Excel at {EXCEL_PATH}")
    except Exception as e:
        print(f"Failed to sync database to Excel: {e}")
        try:
            import streamlit as st
            st.warning("⚠️ Could not sync changes to Excel (is fit_nerd_data.xlsx open in Excel?). Your changes are saved in the app, but Excel sync is pending.")
        except Exception:
            pass
    finally:
        conn.close()

def load_db_from_excel():
    global _last_excel_load_time
    if not os.path.exists(EXCEL_PATH):
        return False
    
    tables = [
        "users",
        "daily_planner",
        "chapters",
        "study_logs",
        "workouts",
        "food_master",
        "diet_logs",
        "sleep_logs",
        "productivity_scores"
    ]
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        xls = pd.ExcelFile(EXCEL_PATH)
        sheet_names = xls.sheet_names
        
        cursor.execute("BEGIN TRANSACTION")
        
        for t in tables:
            if t not in sheet_names:
                continue
            
            df = pd.read_excel(xls, sheet_name=t)
            
            # Align DataFrame columns with target table columns in SQLite
            cursor.execute(f"PRAGMA table_info({t})")
            db_cols = [row[1] for row in cursor.fetchall()]
            df_filtered = df[[c for c in df.columns if c in db_cols]].copy()
            
            # Clear target SQLite table
            cursor.execute(f"DELETE FROM {t}")
            
            # Append rows into table keeping all schemas/constraints
            df_filtered.to_sql(t, conn, if_exists='append', index=False)
            
        conn.commit()
        _last_excel_load_time = os.path.getmtime(EXCEL_PATH)
        print(f"Successfully loaded database from Excel at {EXCEL_PATH}")
        return True
    except Exception as e:
        conn.rollback()
        print(f"Failed to load database from Excel: {e}")
        try:
            import streamlit as st
            st.error(f"⚠️ Failed to load database from Excel: {e}. Keeping existing database state.")
        except Exception:
            pass
        return False
    finally:
        conn.close()

def init_db():
    global _last_excel_load_time
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 1. Users table (Stores profile settings)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT DEFAULT 'CA Student',
        weight REAL DEFAULT 72.0,
        calorie_target REAL DEFAULT 2400.0,
        protein_target REAL DEFAULT 140.0,
        carbs_target REAL DEFAULT 280.0,
        fat_target REAL DEFAULT 70.0,
        exam_date TEXT DEFAULT '2026-11-01',
        theme TEXT DEFAULT 'Dark'
    )
    """)

    # 2. Daily Planner table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS daily_planner (
        date TEXT PRIMARY KEY,
        study_plan REAL DEFAULT 0.0,
        study_actual REAL DEFAULT 0.0,
        gym_plan REAL DEFAULT 0.0,
        gym_actual REAL DEFAULT 0.0,
        sleep_plan REAL DEFAULT 0.0,
        sleep_actual REAL DEFAULT 0.0,
        family_plan REAL DEFAULT 0.0,
        family_actual REAL DEFAULT 0.0,
        leisure_plan REAL DEFAULT 0.0,
        leisure_actual REAL DEFAULT 0.0,
        revision_plan REAL DEFAULT 0.0,
        revision_actual REAL DEFAULT 0.0,
        mock_plan REAL DEFAULT 0.0,
        mock_actual REAL DEFAULT 0.0,
        other_plan REAL DEFAULT 0.0,
        other_actual REAL DEFAULT 0.0
    )
    """)

    # 3. Chapters table (Preloaded ICAI chapters)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS chapters (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject TEXT,
        chapter_num INTEGER,
        chapter_name TEXT,
        weightage TEXT,
        est_hours REAL,
        completion_pct REAL DEFAULT 0.0,
        status TEXT DEFAULT 'Not Started',
        last_updated TEXT
    )
    """)

    # 4. Study Logs table (Historical study entries)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS study_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT,
        subject TEXT,
        chapter_id INTEGER,
        target_hours REAL,
        target_completion REAL,
        actual_hours REAL,
        actual_completion REAL,
        status TEXT,
        FOREIGN KEY(chapter_id) REFERENCES chapters(id)
    )
    """)

    # 5. Workouts table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS workouts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT,
        workout_type TEXT,
        exercise_name TEXT,
        sets INTEGER,
        reps INTEGER,
        weight REAL,
        duration REAL
    )
    """)

    # 6. Food Master table (Preloaded healthy food database)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS food_master (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category TEXT,
        item_name TEXT,
        calories REAL,
        protein REAL,
        carbs REAL,
        fat REAL
    )
    """)

    # 7. Diet Logs table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS diet_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT,
        food_name TEXT,
        meal_type TEXT,
        calories REAL,
        protein REAL,
        carbs REAL,
        fat REAL,
        quantity REAL
    )
    """)

    # 8. Sleep Logs table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sleep_logs (
        date TEXT PRIMARY KEY,
        sleep_time TEXT,
        wake_time TEXT,
        total_hours REAL,
        sleep_quality TEXT
    )
    """)

    # 9. Productivity Scores table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS productivity_scores (
        date TEXT PRIMARY KEY,
        study_score REAL,
        sleep_score REAL,
        gym_score REAL,
        diet_score REAL,
        revision_score REAL,
        family_score REAL,
        total_score REAL
    )
    """)

    # Initialize user profile
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
        INSERT INTO users (id, name, weight, calorie_target, protein_target, carbs_target, fat_target, exam_date, theme)
        VALUES (1, 'CA Student', 72.0, 2400.0, 140.0, 280.0, 70.0, '2026-11-01', 'Dark')
        """)

    conn.commit()
    
    # Preload chapters if empty
    preload_chapters(conn)
    
    # Preload foods if empty
    preload_foods(conn)

    # Load Kaggle diet benchmarks if available
    preload_benchmarks(conn)

    conn.close()

    # Sync with Excel file
    if os.path.exists(EXCEL_PATH):
        mtime = os.path.getmtime(EXCEL_PATH)
        if mtime > _last_excel_load_time:
            # Excel is newer, reload from Excel
            success = load_db_from_excel()
            if success:
                _last_excel_load_time = os.path.getmtime(EXCEL_PATH)
    else:
        # Excel doesn't exist, create it from the current database
        sync_db_to_excel()

def preload_chapters(conn):
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM chapters")
    if cursor.fetchone()[0] > 0:
        return

    chapters_data = [
        # Group 1: FR
        ("FR", 1, "Ind AS 115: Revenue from Contracts with Customers", "High", 15),
        ("FR", 2, "Ind AS 103: Business Combinations", "High", 18),
        ("FR", 3, "Ind AS 110: Consolidated Financial Statements", "High", 20),
        ("FR", 4, "Ind AS 32, 107, 109: Financial Instruments", "High", 25),
        ("FR", 5, "Ind AS 102: Share Based Payments", "Medium", 8),
        ("FR", 6, "Ind AS 16: Property, Plant and Equipment", "Medium", 8),
        ("FR", 7, "Ind AS 36: Impairment of Assets", "Medium", 6),
        ("FR", 8, "Ind AS 19: Employee Benefits", "Medium", 8),
        ("FR", 9, "Analysis of Financial Statements", "Low", 5),

        # Group 1: AFM
        ("AFM", 1, "Security Analysis", "Low", 6),
        ("AFM", 2, "Security Valuation", "Medium", 10),
        ("AFM", 3, "Portfolio Management", "High", 15),
        ("AFM", 4, "Mutual Funds", "Low", 6),
        ("AFM", 5, "Derivatives Analysis and Valuation", "High", 15),
        ("AFM", 6, "Foreign Exchange Exposure & Risk Management", "High", 20),
        ("AFM", 7, "Interest Rate Risk Management", "Medium", 10),
        ("AFM", 8, "Business Valuation", "Medium", 12),
        ("AFM", 9, "Mergers, Acquisitions & Corporate Restructuring", "High", 15),
        ("AFM", 10, "Startup Finance", "Low", 4),

        # Group 1: Audit
        ("Audit", 1, "Quality Control (SQC 1 & SA 220)", "Medium", 8),
        ("Audit", 2, "Audit Planning, Risk Assessment & Internal Control (SA 300, 315, 330)", "High", 12),
        ("Audit", 3, "Audit Evidence (SA 500 Series)", "High", 15),
        ("Audit", 4, "Professional Ethics & CA Act, 1949", "High", 18),
        ("Audit", 5, "Audit Committee & Corporate Governance", "Medium", 6),
        ("Audit", 6, "Audit of Consolidated Financial Statements", "Low", 5),
        ("Audit", 7, "Audit of Banks & Insurance Companies", "Medium", 10),
        ("Audit", 8, "Internal, Concurrent & Operational Audit", "Low", 4),
        ("Audit", 9, "Due Diligence, Investigation & Forensic Audit", "Medium", 6),

        # Group 2: DT
        ("DT", 1, "Profits and Gains of Business or Profession (PGBP)", "High", 25),
        ("DT", 2, "Assessment of Companies & Various Entities", "High", 15),
        ("DT", 3, "Charitable or Religious Trusts", "Medium", 10),
        ("DT", 4, "Transfer Pricing & International Tax", "High", 20),
        ("DT", 5, "Non-Resident Taxation & Double Taxation Relief (DTAA)", "High", 15),
        ("DT", 6, "Tax Deduction at Source (TDS) & Collection (TCS)", "Medium", 8),
        ("DT", 7, "Penalties, Offences & Prosecution", "Low", 6),
        ("DT", 8, "Income from Capital Gains", "Medium", 10),

        # Group 2: IDT
        ("IDT", 1, "Supply under GST & Charge of GST", "Medium", 8),
        ("IDT", 2, "Place, Time and Value of Supply", "High", 12),
        ("IDT", 3, "Input Tax Credit (ITC)", "High", 18),
        ("IDT", 4, "Registration, Invoices & Accounts", "Low", 6),
        ("IDT", 5, "Payment of Tax & Returns", "Medium", 6),
        ("IDT", 6, "Refunds under GST", "Medium", 8),
        ("IDT", 7, "Customs Act: Levies, Valuation & Procedures", "High", 15),
        ("IDT", 8, "Foreign Trade Policy (FTP)", "Low", 5),

        # Group 2: IBS
        ("IBS", 1, "Multi-disciplinary Case Study 1 (FR + AFM + DT)", "Medium", 10),
        ("IBS", 2, "Multi-disciplinary Case Study 2 (Audit + IDT + Law)", "Medium", 10),
        ("IBS", 3, "Multi-disciplinary Case Study 3 (Integrated Group Cases)", "High", 15),
        ("IBS", 4, "Past ICAI Case Studies Analysis", "High", 20),
    ]

    cursor.executemany("""
    INSERT INTO chapters (subject, chapter_num, chapter_name, weightage, est_hours)
    VALUES (?, ?, ?, ?, ?)
    """, chapters_data)
    conn.commit()

def preload_foods(conn):
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM food_master")
    if cursor.fetchone()[0] > 0:
        return

    foods = [
        # Breakfast
        ("Breakfast", "Poha", 250, 4.0, 50.0, 3.0),
        ("Breakfast", "Upma", 270, 6.0, 45.0, 5.0),
        ("Breakfast", "Idli (2 pcs)", 150, 4.0, 30.0, 0.5),
        ("Breakfast", "Plain Dosa", 120, 3.0, 25.0, 3.0),
        ("Breakfast", "Masala Dosa", 250, 4.5, 40.0, 8.0),
        ("Breakfast", "Oats (1 bowl)", 180, 6.0, 32.0, 3.0),
        ("Breakfast", "Boiled Egg (1 pc)", 78, 6.5, 0.6, 5.5),
        ("Breakfast", "Omelette (2 eggs)", 180, 13.0, 2.0, 14.0),
        
        # Lunch & Dinner
        ("Lunch/Dinner", "Roti (Whole Wheat)", 80, 3.0, 15.0, 0.5),
        ("Lunch/Dinner", "White Rice (1 cup cooked)", 200, 4.0, 44.0, 0.5),
        ("Lunch/Dinner", "Brown Rice (1 cup cooked)", 215, 5.0, 45.0, 1.6),
        ("Lunch/Dinner", "Dal (Tadka/Fry - 1 cup)", 150, 8.0, 24.0, 2.0),
        ("Lunch/Dinner", "Paneer Butter Masala (1 cup)", 320, 14.0, 12.0, 24.0),
        ("Lunch/Dinner", "Paneer Bhurji (1 cup)", 280, 16.0, 8.0, 20.0),
        ("Lunch/Dinner", "Chicken Curry (1 cup)", 320, 25.0, 8.0, 15.0),
        ("Lunch/Dinner", "Chicken Breast (100g cooked)", 165, 31.0, 0.0, 3.6),
        ("Lunch/Dinner", "Rajma Masala (1 cup)", 200, 10.0, 35.0, 3.0),
        ("Lunch/Dinner", "Chole Masala (1 cup)", 220, 9.0, 38.0, 4.0),
        ("Lunch/Dinner", "Mixed Vegetable Sabji (1 cup)", 120, 3.0, 15.0, 5.0),
        ("Lunch/Dinner", "Curd (Plain - 1 cup)", 100, 4.0, 5.0, 4.0),
        
        # Snacks
        ("Snacks", "Banana (1 medium)", 105, 1.3, 27.0, 0.3),
        ("Snacks", "Apple (1 medium)", 95, 0.5, 25.0, 0.3),
        ("Snacks", "Cow Milk (1 glass - 250ml)", 150, 8.0, 12.0, 8.0),
        ("Snacks", "Peanut Butter (1 tbsp)", 95, 4.0, 3.0, 8.0),
        ("Snacks", "Almonds (10 pcs)", 70, 2.5, 2.5, 6.0),
        ("Snacks", "Mixed Nuts (Handful - 30g)", 170, 5.0, 10.0, 14.0),
        ("Snacks", "Whey Protein Shake (1 scoop)", 120, 24.0, 3.0, 1.5),
        ("Snacks", "Roasted Chana (1 handful)", 120, 7.0, 19.0, 2.0),
        ("Snacks", "Green Tea (1 cup)", 2, 0.0, 0.2, 0.0),
    ]

    cursor.executemany("""
    INSERT INTO food_master (category, item_name, calories, protein, carbs, fat)
    VALUES (?, ?, ?, ?, ?, ?)
    """, foods)
    conn.commit()

def preload_benchmarks(conn):
    csv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "healthy_diet_calorie_intake.csv")
    if os.path.exists(csv_path):
        try:
            df = pd.read_csv(csv_path)
            # Write to SQLite database
            df.to_sql('diet_benchmarks', conn, if_exists='replace', index=False)
            conn.commit()
            print("Loaded Kaggle diet benchmarks table successfully!")
        except Exception as e:
            print("Failed to preload Kaggle diet benchmarks:", str(e))
    else:
        print("Kaggle diet benchmarks CSV not found in workspace, skipping load.")

# Initialize when executed directly
if __name__ == "__main__":
    init_db()
    print("Database initialized successfully at:", DB_PATH)
