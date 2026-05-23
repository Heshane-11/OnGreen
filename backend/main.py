import os
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from datetime import date
from typing import List, Optional

from backend.database import engine, Base, get_db
from backend import models, schemas, crud

# Initialize DB tables (SQLite creates the file automatically)
Base.metadata.create_all(bind=engine)

app = FastAPI(title="OnGreen API", version="1.0.0")

# Enable CORS for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Seed profile on startup
@app.on_event("startup")
def startup_populate():
    db = next(get_db())
    try:
        crud.get_user_profile(db)
    finally:
        db.close()

# API ENDPOINTS

# --- Profile & Shield Management ---
@app.get("/api/profile", response_model=schemas.UserProfileResponse)
def read_profile(db: Session = Depends(get_db)):
    """
    Get user profile detailing remaining streak shields.
    """
    return crud.get_user_profile(db)

# --- Analytics ---
@app.get("/api/analytics", response_model=schemas.AnalyticsResponse)
def read_analytics(db: Session = Depends(get_db)):
    """
    Fetch priority completion rates, weekly consistency, and log category counts.
    """
    return crud.get_analytics_data(db)

# --- Reset Logic Trigger ---
@app.post("/api/logs/trigger-reset", response_model=dict)
def trigger_reset(request: schemas.ResetTriggerRequest = None, db: Session = Depends(get_db)):
    """
    Evaluates past days and clones daily tasks.
    Returns shield_earned > 0 when a 6-day milestone was hit.
    """
    client_today = request.client_today if request else date.today()
    logs, current_streak, shields_earned = crud.evaluate_daily_logs(db, client_today)
    return {
        "status": "success",
        "current_streak": current_streak,
        "logs_count": len(logs),
        "shields_earned": shields_earned
    }

@app.get("/api/logs", response_model=List[schemas.DailyLogResponse])
def read_logs(db: Session = Depends(get_db)):
    """
    Get all daily logs for the contribution grid.
    """
    return crud.get_daily_logs(db)

@app.get("/api/logs/{date_str}", response_model=dict)
def read_log_details(date_str: str, db: Session = Depends(get_db)):
    """
    Fetch the status, streak, and list of daily/one-off tasks for a past day.
    """
    try:
        log_date = date.fromisoformat(date_str)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")
        
    log = crud.get_daily_log_by_date(db, log_date)
    tasks = crud.get_tasks_for_log_date(db, log_date)
    
    return {
        "date": date_str,
        "status": log.status if log else "Gray",
        "current_streak": log.current_streak if log else 0,
        "tasks": [schemas.TaskResponse.model_validate(t) for t in tasks]
    }

# --- Tasks CRUD ---
@app.get("/api/tasks", response_model=List[schemas.TaskResponse])
def read_tasks(task_date: Optional[date] = None, db: Session = Depends(get_db)):
    """
    Read tasks for a date (includes running timeline tasks).
    If no date is provided, defaults to today.
    """
    query_date = task_date or date.today()
    return crud.get_tasks_for_date(db, query_date)

@app.post("/api/tasks", response_model=schemas.TaskResponse)
def create_new_task(task: schemas.TaskCreate, db: Session = Depends(get_db)):
    """
    Create a new task.
    """
    return crud.create_task(db, task)

@app.patch("/api/tasks/{task_id}", response_model=schemas.TaskResponse)
def update_existing_task(task_id: int, task_update: schemas.TaskUpdate, db: Session = Depends(get_db)):
    """
    Update a task (e.g. toggle completed_status, update details).
    """
    updated = crud.update_task(db, task_id, task_update)
    if not updated:
        raise HTTPException(status_code=404, detail="Task not found")
    return updated

@app.delete("/api/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_existing_task(task_id: int, db: Session = Depends(get_db)):
    """
    Delete a task.
    """
    success = crud.delete_task(db, task_id)
    if not success:
        raise HTTPException(status_code=404, detail="Task not found")
    return None

# --- Milestones CRUD ---
@app.post("/api/tasks/{task_id}/milestones", response_model=schemas.MilestoneResponse)
def create_task_milestone(task_id: int, milestone: schemas.MilestoneCreate, db: Session = Depends(get_db)):
    """
    Create a milestone for a Timeline task.
    """
    db_task = crud.get_task(db, task_id)
    if not db_task or db_task.task_type != "Timeline":
        raise HTTPException(status_code=400, detail="Milestones can only be created for Timeline tasks.")
    return crud.create_milestone(db, task_id, milestone)

@app.patch("/api/milestones/{milestone_id}", response_model=schemas.MilestoneResponse)
def update_task_milestone(milestone_id: int, milestone_update: schemas.MilestoneUpdate, db: Session = Depends(get_db)):
    """
    Toggle milestone completion status.
    """
    updated = crud.update_milestone(db, milestone_id, milestone_update)
    if not updated:
        raise HTTPException(status_code=404, detail="Milestone not found")
    return updated

@app.delete("/api/milestones/{milestone_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task_milestone(milestone_id: int, db: Session = Depends(get_db)):
    """
    Delete a milestone.
    """
    success = crud.delete_milestone(db, milestone_id)
    if not success:
        raise HTTPException(status_code=404, detail="Milestone not found")
    return None

# --- AI Core Integrations ---
@app.post("/api/tasks/{task_id}/ai-milestones", response_model=schemas.TaskResponse)
def generate_milestones_for_task(task_id: int, db: Session = Depends(get_db)):
    """
    Leverages Gemini AI to generate 4-5 actionable sub-task milestones for a Timeline project.
    """
    db_task = crud.get_task(db, task_id)
    if not db_task or db_task.task_type != "Timeline":
        raise HTTPException(status_code=400, detail="Milestones can only be created for Timeline tasks.")
        
    from backend.ai import generate_milestones
    milestone_titles = generate_milestones(db_task.title, db_task.note)
    
    # Delete existing milestones first to avoid duplicates when regenerating
    for m in list(db_task.milestones):
        db.delete(m)
    db.commit()
    
    # Create the new milestones
    for title in milestone_titles:
        crud.create_milestone(db, task_id, schemas.MilestoneCreate(title=title))
        
    db.refresh(db_task)
    return db_task

@app.get("/api/ai/coach", response_model=dict)
def read_ai_coach_message(db: Session = Depends(get_db)):
    """
    Queries history and current streak to generate motivational roast/toast feedback from the AI coach.
    """
    profile = crud.get_user_profile(db)
    logs = crud.get_daily_logs(db)
    
    green_count = sum(1 for l in logs if l.status == "Green")
    red_count = sum(1 for l in logs if l.status == "Red")
    yellow_count = sum(1 for l in logs if l.status == "Yellow")
    
    latest_log = db.query(models.DailyLog).order_by(models.DailyLog.date.desc()).first()
    current_streak = latest_log.current_streak if latest_log else 0
    
    from backend.ai import generate_coach_message
    message = generate_coach_message(current_streak, green_count, red_count, yellow_count)
    return {
        "streak": current_streak,
        "message": message
    }

@app.get("/api/ai/predict-priority", response_model=dict)
def predict_priority_suggestion(title: str, db: Session = Depends(get_db)):
    """
    Analyzes historical completion of tasks with similar titles when marked as Low priority.
    """
    similar_tasks = db.query(models.Task).filter(
        models.Task.task_type.in_(["Daily", "One-Off"]),
        models.Task.title.ilike(f"%{title}%")
    ).all()
    
    if not similar_tasks:
        return {"suggest_bump": False}
        
    low_tasks = [t for t in similar_tasks if t.priority == "Low"]
    if not low_tasks:
        return {"suggest_bump": False}
        
    missed_low = [t for t in low_tasks if not t.completed_status]
    missed_rate = len(missed_low) / len(low_tasks)
    
    if len(low_tasks) >= 2 and missed_rate >= 0.5:
        return {
            "suggest_bump": True,
            "message": "Hey, you usually miss this when it's Low priority. Let's bump it up to protect your streak today!"
        }
        
    return {"suggest_bump": False}

@app.post("/api/ai/architect-timeline", response_model=dict)
def generate_architect_timeline_endpoint(payload: dict, db: Session = Depends(get_db)):
    """
    Accepts the user's life story, runs AI analysis (tone, mode, disturbances),
    generates an optimized daily timeline, and injects antidote tasks into DB.
    """
    story = payload.get("story", "").strip()
    if not story or len(story) < 20:
        raise HTTPException(status_code=400, detail="Story is too short. Please provide more detail.")

    from backend.ai import generate_architect_timeline
    result = generate_architect_timeline(story)

    # --- Live DB Injection: Save antidote tasks as One-Off tasks for today ---
    today = date.today()
    injected = []
    for antidote in result.get("antidote_tasks", []):
        title = antidote.get("title", "Antidote Task")
        note  = antidote.get("note", "")
        priority = antidote.get("priority", "Urgent")

        # Avoid duplicate injection on repeated calls
        existing = db.query(models.Task).filter(
            models.Task.title == title,
            models.Task.date == today
        ).first()
        if not existing:
            new_task = models.Task(
                title=title,
                note=note,
                task_type="One-Off",
                date=today,
                priority=priority,
                completed_status=False
            )
            db.add(new_task)
            injected.append(title)
    db.commit()

    result["injected_tasks"] = injected
    return result

@app.get("/api/ai/key-status", response_model=dict)
def get_key_status_endpoint():
    from backend import ai
    return {"has_key": bool(ai.api_key)}

@app.post("/api/ai/set-key", response_model=dict)
def set_key_endpoint(payload: dict):
    key = payload.get("api_key", "").strip()
    if not key:
        raise HTTPException(status_code=400, detail="API key is required.")
    from backend import ai
    ai.set_api_key(key)
    return {"status": "success", "message": "API key updated successfully."}

@app.post("/api/ai/architect-chat", response_model=dict)
def architect_chat_endpoint(payload: dict, db: Session = Depends(get_db)):
    """
    Stateful ARIA chatbot endpoint.
    Accepts: { chat_history: [{role: "user"|"assistant", content: "..."}] }
    Returns: { reply, timeline_data, inject_tasks, injected_count }
    """
    chat_history = payload.get("chat_history", [])
    if not chat_history:
        raise HTTPException(status_code=400, detail="chat_history is required and must not be empty.")

    from backend.ai import chat_with_architect
    result = chat_with_architect(chat_history)

    # Live DB Injection: persist any tasks ARIA decided to inject
    today = date.today()
    injected_count = 0
    for task_data in result.get("inject_tasks", []):
        title    = task_data.get("title", "AI Habit Task")
        note     = task_data.get("note", "")
        t_type   = task_data.get("task_type", "Daily")
        priority = task_data.get("priority", "Med")
        # Deduplicate
        existing = db.query(models.Task).filter(
            models.Task.title == title,
            models.Task.date  == today
        ).first()
        if not existing:
            db.add(models.Task(
                title=title, note=note, task_type=t_type,
                date=today, priority=priority, completed_status=False
            ))
            injected_count += 1
    if injected_count:
        db.commit()

    result["injected_count"] = injected_count
    return result

# Serve Frontend static files
# Resolve frontend folder absolute path relative to this file
backend_dir = os.path.dirname(os.path.abspath(__file__))
frontend_path = os.path.join(os.path.dirname(backend_dir), "frontend")

if not os.path.exists(frontend_path):
    os.makedirs(frontend_path)

# Serving static files
app.mount("/frontend", StaticFiles(directory=frontend_path), name="frontend")

@app.get("/")
def serve_index():
    return FileResponse(os.path.join(frontend_path, "index.html"))

@app.get("/history")
def serve_history():
    return FileResponse(os.path.join(frontend_path, "history.html"))

@app.get("/architect")
def serve_architect():
    return FileResponse(os.path.join(frontend_path, "architect.html"))

@app.get("/{file_name}")
def serve_static_root_files(file_name: str):
    file_path = os.path.join(frontend_path, file_name)
    if os.path.exists(file_path):
        return FileResponse(file_path)
    raise HTTPException(status_code=404, detail="File not found")
