import sys
import os
from datetime import date, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add current workspace directory to sys.path to allow imports
sys.path.append(os.getcwd())

from backend import models, crud, schemas
from backend.database import Base

# Setup separate test database (in-memory SQLite)
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def run_tests():
    print("--- STARTING TESTS FOR ONGREEN BACKEND (WITH SHIELDS) ---")
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()

    try:
        # Define relative dates
        today = date.today()
        day_1 = today - timedelta(days=5)  # 5 days ago
        day_2 = today - timedelta(days=4)  # 4 days ago
        day_3 = today - timedelta(days=3)  # 3 days ago
        day_4 = today - timedelta(days=2)  # 2 days ago
        day_5 = today - timedelta(days=1)  # Yesterday (1 day ago)

        print(f"Today: {today}, Day 1: {day_1}, Day 2: {day_2}, Day 3: {day_3}, Day 4: {day_4}, Day 5: {day_5}")

        # Initialize Profile with 1 shield
        profile = crud.get_user_profile(db)
        profile.streak_shields = 1
        db.commit()

        # --- TEST CASE 1: All tasks completed on Day 1 ---
        t1 = models.Task(
            task_type="Daily",
            title="Read 10 pages",
            priority="Med",
            completed_status=True,
            date=day_1
        )
        t2 = models.Task(
            task_type="One-Off",
            title="Pay electricity bill",
            priority="High",
            completed_status=True,
            date=day_1
        )
        db.add_all([t1, t2])
        db.commit()

        print("\nEvaluating Day 1 (triggered on Day 2)...")
        logs, streak, shields_earned = crud.evaluate_daily_logs(db, day_2)
        
        log_day_1 = db.query(models.DailyLog).filter(models.DailyLog.date == day_1).first()
        assert log_day_1 is not None, "Log for Day 1 should exist"
        assert log_day_1.status == "Green", f"Day 1 status should be Green, got {log_day_1.status}"
        assert log_day_1.current_streak == 1, f"Streak should be 1, got {log_day_1.current_streak}"
        print("[OK] Test Case 1 Passed: Day 1 evaluates to Green, streak incremented to 1.")

        # --- TEST CASE 2: Missed task on Day 2 (Shield Active) ---
        # "Read 10 pages" cloned to Day 2. Let's leave it uncompleted.
        # Check that we have a shield.
        assert profile.streak_shields == 1, f"Should start with 1 shield, got {profile.streak_shields}"

        print("\nEvaluating Day 2 (triggered on Day 3)...")
        logs, streak, shields_earned = crud.evaluate_daily_logs(db, day_3)

        # Log for Day 2 should be Yellow (Shielded) and Streak should stay 1
        log_day_2 = db.query(models.DailyLog).filter(models.DailyLog.date == day_2).first()
        assert log_day_2 is not None, "Log for Day 2 should exist"
        assert log_day_2.status == "Yellow", f"Day 2 status should be Yellow (Shielded), got {log_day_2.status}"
        assert log_day_2.current_streak == 1, f"Streak should hold at 1, got {log_day_2.current_streak}"
        
        # Profile shields should be decremented to 0
        db.refresh(profile)
        assert profile.streak_shields == 0, f"Streak shield should be consumed (0), got {profile.streak_shields}"
        print("[OK] Test Case 2 Passed: Day 2 evaluates to Yellow, shield consumed, streak held at 1.")

        # --- TEST CASE 3: Missed task on Day 3 (No Shields) ---
        # "Read 10 pages" cloned to Day 3. Let's leave it uncompleted again.
        print("\nEvaluating Day 3 (triggered on Day 4)...")
        logs, streak, shields_earned = crud.evaluate_daily_logs(db, day_4)

        # Log for Day 3 should be Red and Streak should reset to 0
        log_day_3 = db.query(models.DailyLog).filter(models.DailyLog.date == day_3).first()
        assert log_day_3 is not None, "Log for Day 3 should exist"
        assert log_day_3.status == "Red", f"Day 3 status should be Red (No Shield), got {log_day_3.status}"
        assert log_day_3.current_streak == 0, f"Streak should reset to 0, got {log_day_3.current_streak}"
        print("[OK] Test Case 3 Passed: Day 3 evaluates to Red (no shields), streak reset to 0.")

        # --- TEST CASE 4: Empty Day on Day 4 (pause streak) ---
        # Delete tasks on Day 4 to simulate an empty day
        db.query(models.Task).filter(models.Task.date == day_4).delete()
        
        # Set previous day streak manually to 3 to verify it is held
        log_day_3.current_streak = 3
        db.commit()

        print("\nEvaluating Day 4 (triggered on Day 5)...")
        logs, streak, shields_earned = crud.evaluate_daily_logs(db, day_5)

        # Log for Day 4 should be Gray and Streak should hold at 3
        log_day_4 = db.query(models.DailyLog).filter(models.DailyLog.date == day_4).first()
        assert log_day_4 is not None, "Log for Day 4 should exist"
        assert log_day_4.status == "Gray", f"Day 4 status should be Gray, got {log_day_4.status}"
        assert log_day_4.current_streak == 3, f"Streak should hold at 3, got {log_day_4.current_streak}"
        print("[OK] Test Case 4 Passed: Empty day evaluates to Gray, streak successfully held (paused) at 3.")

        # --- TEST CASE 5: Analytics aggregation ---
        print("\nTesting analytics aggregation...")
        analytics = crud.get_analytics_data(db)
        print(f"Analytics output: {analytics}")
        assert "priority_rates" in analytics
        assert "weekly_activity" in analytics
        assert "log_counts" in analytics
        assert analytics["log_counts"]["Green"] == 1
        assert analytics["log_counts"]["Yellow"] == 1
        assert analytics["log_counts"]["Red"] == 1
        assert analytics["log_counts"]["Gray"] == 1
        print("[OK] Test Case 5 Passed: Analytics successfully calculates rates and log category counts.")

        print("\n--- ALL BACKEND TESTS PASSED SUCCESSFULLY! ---")

    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)

if __name__ == "__main__":
    run_tests()
