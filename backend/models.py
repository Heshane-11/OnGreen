from sqlalchemy import Column, Integer, String, Boolean, Date, ForeignKey
from sqlalchemy.orm import relationship
from backend.database import Base

class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    task_type = Column(String, nullable=False)  # "Daily", "One-Off", "Timeline"
    title = Column(String, nullable=False)
    note = Column(String, nullable=True)
    priority = Column(String, nullable=False)  # "Low", "Med", "High", "Urgent"
    completed_status = Column(Boolean, default=False)
    date = Column(Date, nullable=False)
    start_date = Column(Date, nullable=True)  # Used for Timeline
    end_date = Column(Date, nullable=True)    # Used for Timeline

    # Relationships
    milestones = relationship("Milestone", back_populates="task", cascade="all, delete-orphan", lazy="joined")

class Milestone(Base):
    __tablename__ = "milestones"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False)
    title = Column(String, nullable=False)
    is_completed = Column(Boolean, default=False)

    # Relationships
    task = relationship("Task", back_populates="milestones")

class DailyLog(Base):
    __tablename__ = "daily_logs"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, unique=True, index=True, nullable=False)
    status = Column(String, nullable=False)  # "Green", "Red", "Gray", "Yellow"
    current_streak = Column(Integer, default=0)

class UserProfile(Base):
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, index=True)
    streak_shields = Column(Integer, default=1)
