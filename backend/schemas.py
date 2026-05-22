from pydantic import BaseModel, Field
from datetime import date
from typing import Optional, List, Dict

# Milestone Schemas
class MilestoneBase(BaseModel):
    title: str = Field(..., min_length=1)
    is_completed: bool = False

class MilestoneCreate(BaseModel):
    title: str = Field(..., min_length=1)

class MilestoneUpdate(BaseModel):
    is_completed: Optional[bool] = None

class MilestoneResponse(MilestoneBase):
    id: int
    task_id: int

    class Config:
        from_attributes = True

# Task Schemas
class TaskBase(BaseModel):
    task_type: str = Field(..., description="Daily, One-Off, or Timeline")
    title: str = Field(..., min_length=1)
    note: Optional[str] = None
    priority: str = Field("Med", description="Low, Med, High, Urgent")
    date: date
    start_date: Optional[date] = None
    end_date: Optional[date] = None

class TaskCreate(TaskBase):
    pass

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    note: Optional[str] = None
    priority: Optional[str] = None
    completed_status: Optional[bool] = None
    date: Optional[date] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None

class TaskResponse(TaskBase):
    id: int
    completed_status: bool
    milestones: List[MilestoneResponse] = []

    class Config:
        from_attributes = True

# Daily Log Schemas
class DailyLogResponse(BaseModel):
    id: int
    date: date
    status: str
    current_streak: int

    class Config:
        from_attributes = True

class ResetTriggerRequest(BaseModel):
    client_today: date

# User Profile Schema
class UserProfileResponse(BaseModel):
    id: int
    streak_shields: int

    class Config:
        from_attributes = True

# Analytics Schema
class AnalyticsResponse(BaseModel):
    priority_rates: Dict[str, float]
    weekly_activity: Dict[str, float]
    log_counts: Dict[str, int]
