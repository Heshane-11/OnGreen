from sqlalchemy.orm import Session
from datetime import date, timedelta
from typing import List, Optional, Dict
from backend import models, schemas

# Tasks CRUD
def get_task(db: Session, task_id: int):
    return db.query(models.Task).filter(models.Task.id == task_id).first()

def get_tasks(db: Session, task_type: Optional[str] = None, task_date: Optional[date] = None):
    query = db.query(models.Task)
    if task_type:
        query = query.filter(models.Task.task_type == task_type)
    if task_date:
        query = query.filter(models.Task.date == task_date)
    return query.all()

def get_tasks_for_date(db: Session, task_date: date):
    # Daily and One-Off are date-specific.
    # Timeline tasks are active if the given date falls between start_date and end_date.
    daily_oneoff = db.query(models.Task).filter(
        models.Task.task_type.in_(["Daily", "One-Off"]),
        models.Task.date == task_date
    ).all()
    
    timeline = db.query(models.Task).filter(
        models.Task.task_type == "Timeline",
        models.Task.start_date <= task_date,
        models.Task.end_date >= task_date
    ).all()
    
    return daily_oneoff + timeline

def create_task(db: Session, task: schemas.TaskCreate):
    db_task = models.Task(
        task_type=task.task_type,
        title=task.title,
        note=task.note,
        priority=task.priority,
        completed_status=False,
        date=task.date,
        start_date=task.start_date if task.task_type == "Timeline" else None,
        end_date=task.end_date if task.task_type == "Timeline" else None
    )
    db.add(db_task)
    db.commit()
    db.refresh(db_task)
    return db_task

def update_task(db: Session, task_id: int, task_update: schemas.TaskUpdate):
    db_task = get_task(db, task_id)
    if not db_task:
        return None
    
    update_data = task_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_task, key, value)
        
    db.commit()
    db.refresh(db_task)
    return db_task

def delete_task(db: Session, task_id: int):
    db_task = get_task(db, task_id)
    if not db_task:
        return False
    db.delete(db_task)
    db.commit()
    return True

# Milestones CRUD
def create_milestone(db: Session, task_id: int, milestone: schemas.MilestoneCreate):
    db_milestone = models.Milestone(
        task_id=task_id,
        title=milestone.title,
        is_completed=False
    )
    db.add(db_milestone)
    db.commit()
    db.refresh(db_milestone)
    
    # Recalculate parent task completion
    recalculate_task_completion(db, task_id)
    
    return db_milestone

def update_milestone(db: Session, milestone_id: int, milestone_update: schemas.MilestoneUpdate):
    db_milestone = db.query(models.Milestone).filter(models.Milestone.id == milestone_id).first()
    if not db_milestone:
        return None
        
    update_data = milestone_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_milestone, key, value)
        
    db.commit()
    db.refresh(db_milestone)
    
    # Recalculate parent task completion
    recalculate_task_completion(db, db_milestone.task_id)
    
    return db_milestone

def delete_milestone(db: Session, milestone_id: int):
    db_milestone = db.query(models.Milestone).filter(models.Milestone.id == milestone_id).first()
    if not db_milestone:
        return False
        
    task_id = db_milestone.task_id
    db.delete(db_milestone)
    db.commit()
    
    # Recalculate parent task completion
    recalculate_task_completion(db, task_id)
    
    return True

def recalculate_task_completion(db: Session, task_id: int):
    db_task = get_task(db, task_id)
    if db_task and db_task.task_type == "Timeline":
        milestones = db_task.milestones
        if milestones:
            all_completed = all(m.is_completed for m in milestones)
            db_task.completed_status = all_completed
            db.commit()
            db.refresh(db_task)

# User Profile / Shield CRUD
def get_user_profile(db: Session):
    profile = db.query(models.UserProfile).filter(models.UserProfile.id == 1).first()
    if not profile:
        profile = models.UserProfile(id=1, streak_shields=1)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile

# (Manual replenish removed — shields are earned automatically via 6-day streaks)

# Daily Logs CRUD
def get_daily_logs(db: Session):
    return db.query(models.DailyLog).order_by(models.DailyLog.date.asc()).all()

def get_daily_log_by_date(db: Session, log_date: date):
    return db.query(models.DailyLog).filter(models.DailyLog.date == log_date).first()

def get_tasks_for_log_date(db: Session, log_date: date):
    return db.query(models.Task).filter(
        models.Task.task_type.in_(["Daily", "One-Off"]),
        models.Task.date == log_date
    ).all()

# Reset Logic with Streak Shield Safeguards + Auto Shield Award
SHIELD_MILESTONE = 6  # Award +1 shield every N consecutive Green days

def evaluate_daily_logs(db: Session, client_today: date):
    """Evaluates all unevaluated past days, creates DailyLog entries,
    clones Daily tasks, consumes/awards shields, and returns
    (logs, current_streak, shield_earned_count)."""
    latest_log = db.query(models.DailyLog).order_by(models.DailyLog.date.desc()).first()

    if latest_log:
        start_eval_date = latest_log.date + timedelta(days=1)
        current_streak = latest_log.current_streak
    else:
        oldest_task = db.query(models.Task).filter(
            models.Task.task_type.in_(["Daily", "One-Off"])
        ).order_by(models.Task.date.asc()).first()
        if oldest_task:
            start_eval_date = oldest_task.date
        else:
            return [], 0, 0
        current_streak = 0

    yesterday = client_today - timedelta(days=1)
    if start_eval_date > yesterday:
        return get_daily_logs(db), current_streak, 0

    profile = get_user_profile(db)
    shields_earned = 0

    current_date = start_eval_date
    while current_date <= yesterday:
        existing_log = db.query(models.DailyLog).filter(models.DailyLog.date == current_date).first()
        if existing_log:
            current_streak = existing_log.current_streak
            current_date += timedelta(days=1)
            continue

        tasks = db.query(models.Task).filter(
            models.Task.task_type.in_(["Daily", "One-Off"]),
            models.Task.date == current_date
        ).all()

        if not tasks:
            status = "Gray"  # streak held/paused
        else:
            all_completed = all(t.completed_status for t in tasks)
            if all_completed:
                status = "Green"
                current_streak += 1
                # Auto-award shield at every 6-day milestone
                if current_streak % SHIELD_MILESTONE == 0:
                    profile.streak_shields += 1
                    shields_earned += 1
            else:
                if profile.streak_shields > 0:
                    profile.streak_shields -= 1
                    status = "Yellow"  # shield absorbed the miss
                else:
                    status = "Red"
                    current_streak = 0

        db_log = models.DailyLog(date=current_date, status=status, current_streak=current_streak)
        db.add(db_log)

        # Clone Daily tasks forward
        for dt in [t for t in tasks if t.task_type == "Daily"]:
            next_day = current_date + timedelta(days=1)
            exists = db.query(models.Task).filter(
                models.Task.task_type == "Daily",
                models.Task.date == next_day,
                models.Task.title == dt.title
            ).first()
            if not exists:
                db.add(models.Task(
                    task_type="Daily", title=dt.title, note=dt.note,
                    priority=dt.priority, completed_status=False, date=next_day
                ))

        current_date += timedelta(days=1)

    db.commit()
    db.refresh(profile)
    return get_daily_logs(db), current_streak, shields_earned

# Task Analytics aggregation
def get_analytics_data(db: Session) -> Dict:
    # 1. Completion Rate by Priority (for non-timeline tasks)
    priorities = ["Low", "Med", "High", "Urgent"]
    priority_rates = {}
    for prio in priorities:
        total = db.query(models.Task).filter(
            models.Task.task_type.in_(["Daily", "One-Off"]),
            models.Task.priority == prio
        ).count()
        completed = db.query(models.Task).filter(
            models.Task.task_type.in_(["Daily", "One-Off"]),
            models.Task.priority == prio,
            models.Task.completed_status == True
        ).count()
        priority_rates[prio] = completed / total if total > 0 else 0.0

    # 2. Weekly Activity (Green day consistency by day of week)
    logs = db.query(models.DailyLog).all()
    weekday_counts = {i: {"green": 0, "total": 0} for i in range(7)}
    # Date.weekday(): 0 = Monday, 6 = Sunday
    for log in logs:
        wd = log.date.weekday()
        weekday_counts[wd]["total"] += 1
        if log.status == "Green":
            weekday_counts[wd]["green"] += 1
            
    weekdays_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    weekly_activity = {}
    for i, name in enumerate(weekdays_names):
        counts = weekday_counts[i]
        weekly_activity[name] = counts["green"] / counts["total"] if counts["total"] > 0 else 0.0

    # 3. Log Counts
    log_counts = {
        "Green": db.query(models.DailyLog).filter(models.DailyLog.status == "Green").count(),
        "Red": db.query(models.DailyLog).filter(models.DailyLog.status == "Red").count(),
        "Yellow": db.query(models.DailyLog).filter(models.DailyLog.status == "Yellow").count(),
        "Gray": db.query(models.DailyLog).filter(models.DailyLog.status == "Gray").count(),
    }

    return {
        "priority_rates": priority_rates,
        "weekly_activity": weekly_activity,
        "log_counts": log_counts
    }
