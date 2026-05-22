import os
import json
import google.generativeai as genai
from typing import List, Optional

# Load .env file manually at startup if it exists
def load_dotenv():
    if os.path.exists(".env"):
        with open(".env", "r") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    parts = line.split("=", 1)
                    if len(parts) == 2:
                        key = parts[0].strip()
                        val = parts[1].strip()
                        os.environ[key] = val

load_dotenv()

# Read API Key from environment variables
api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
if api_key:
    genai.configure(api_key=api_key)

def set_api_key(new_key: str):
    """
    Dynamically update API key in backend memory and persist to local .env
    """
    global api_key
    api_key = new_key.strip()
    genai.configure(api_key=api_key)
    try:
        with open(".env", "w") as f:
            f.write(f"GEMINI_API_KEY={api_key}\n")
    except Exception as e:
        print(f"[AI Config Error] Failed to persist API key to .env: {e}")

def get_model():
    return genai.GenerativeModel("gemini-2.5-flash")


def generate_milestones(project_title: str, project_note: Optional[str] = None) -> List[str]:
    """
    Given a project title, calls Gemini to split it into 4-5 sub-tasks.
    """
    if not api_key:
        return [
            "Research and Initial Planning",
            "Core Implementation Phase",
            "Testing and Refinement",
            "Final Deployment and Review"
        ]
    
    prompt = f"""
    You are an expert project management assistant.
    The user is starting a timeline project:
    Title: "{project_title}"
    {f'Description: "{project_note}"' if project_note else ''}
    
    Generate exactly 4 to 5 highly actionable, sequential, and logical sub-task milestones for this project.
    Provide your output ONLY as a raw JSON list of strings, for example:
    ["Milestone 1", "Milestone 2", "Milestone 3", "Milestone 4"]
    Do not add any markdown formatting (like ```json), explanation, or other text.
    """
    try:
        model = get_model()
        response = model.generate_content(prompt)
        text = response.text.strip()
        
        # Clean markdown formatting if present
        if text.startswith("```"):
            lines = text.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines[-1].startswith("```"):
                lines = lines[:-1]
            text = "\n".join(lines).strip()
            
        milestones = json.loads(text)
        if isinstance(milestones, list) and len(milestones) >= 3:
            return [str(m).strip() for m in milestones[:5]]
    except Exception as e:
        print(f"[AI Error] Failed to generate milestones: {e}")
    
    # Sensible fallback list
    return [
        "Define requirements & scope",
        "Setup workspace & initial scaffolding",
        "Build core prototype features",
        "Polish interface & interactions",
        "Perform final verification"
    ]

def generate_coach_message(streak: int, green_count: int, red_count: int, yellow_count: int) -> str:
    """
    Generates a witty accountability coach message (toast or roast) based on streak and logs.
    """
    if not api_key:
        if red_count > 0:
            return "Streak Shields are great, but missed days hurt streak momentum. Pick yourself up and get OnGreen today!"
        return f"Tremendous energy! You're carrying a {streak}-day OnGreen streak with total completion. Keep flying high!"

    prompt = f"""
    You are a hilarious, highly motivating personal productivity coach.
    The user's current productivity stats:
    - Current OnGreen Streak: {streak} days
    - Days 100% Completed (Green): {green_count} days
    - Days Missed (Red): {red_count} days
    - Shielded Days (Yellow): {yellow_count} days

    Based on this, generate a witty, engaging, exactly 2-sentence accountability feedback statement:
    - If they have a high green streak (or no red days), give them a celebratory, enthusiastic 'Toast' (but with a funny, quirky coach edge).
    - If they have recently missed days (red days > 0), give them a funny, slightly sarcastic but highly motivational 'Roast' that pushes them to protect their streak.
    Keep it strictly to exactly two sentences. Be punchy and memorable.
    """
    try:
        model = get_model()
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        print(f"[AI Error] Failed to generate coach message: {e}")
        if red_count > 0:
            return "Streak Shields are great, but missed days hurt streak momentum. Pick yourself up and get OnGreen today!"
        return f"Tremendous energy! You're carrying a {streak}-day OnGreen streak with total completion. Keep flying high!"


def generate_architect_timeline(story: str) -> dict:
    """
    Ingests the user's life story, performs psychological tone analysis,
    detects Chill vs Hardcore mode, extracts disturbances, and returns
    a structured optimized daily timeline with antidote tasks.
    """
    FALLBACK = {
        "mode": "hardcore",
        "mode_reason": "You appear goal-driven and focused. A dense, optimized schedule has been generated.",
        "timeline_blocks": [
            {"time": "6:00 AM", "title": "Morning Mindset", "type": "mindfulness", "duration_mins": 20, "description": "Journaling, breathing, and setting daily intentions."},
            {"time": "6:20 AM", "title": "Physical Training", "type": "exercise", "duration_mins": 45, "description": "Workout — build discipline, not just muscles."},
            {"time": "7:05 AM", "title": "Healthy Breakfast", "type": "break", "duration_mins": 25, "description": "Fuel your brain. No screens during this block."},
            {"time": "7:30 AM", "title": "Deep Work Sprint 1", "type": "work", "duration_mins": 90, "description": "Your hardest, most important task of the day — phone off."},
            {"time": "9:00 AM", "title": "Short Recovery", "type": "break", "duration_mins": 15, "description": "Walk, stretch, hydrate. Do not check social media."},
            {"time": "9:15 AM", "title": "Learning Block", "type": "learning", "duration_mins": 60, "description": "Study, read, or upskill in your priority domain."},
            {"time": "10:15 AM", "title": "Communication Batch", "type": "work", "duration_mins": 30, "description": "Handle emails and messages in one focused batch."},
            {"time": "12:00 PM", "title": "Lunch + Recharge", "type": "break", "duration_mins": 45, "description": "Eat mindfully. A short walk resets your focus for the afternoon."},
            {"time": "1:00 PM", "title": "Deep Work Sprint 2", "type": "work", "duration_mins": 90, "description": "Second major focus session — creative or analytical work."},
            {"time": "3:00 PM", "title": "Admin & Planning", "type": "work", "duration_mins": 45, "description": "Respond to lower-priority tasks and plan the next day."},
        ],
        "antidote_tasks": [
            {"title": "Digital Detox Block (2 hrs no phone)", "note": "Counteracts doom-scrolling and screen addiction with a protected focus window.", "priority": "Urgent"},
            {"title": "Accountability Check-In", "note": "Review if you stuck to the schedule and log what pulled you off track.", "priority": "High"},
        ]
    }

    if not api_key:
        return FALLBACK

    prompt = f"""
You are an expert life coach, behavioral psychologist, and productivity architect.
The user has shared their life situation and challenges below.

USER STORY:
\"\"\"{story}\"\"\"

Analyze this story deeply and produce a personalized optimized daily schedule. Respond ONLY with a raw JSON object — no markdown, no code fences, no explanation text outside the JSON.

JSON Structure:
{{
  "mode": "chill" or "hardcore",
  "mode_reason": "One sentence explaining why this mode was selected based on the story's emotional tone",
  "timeline_blocks": [
    {{
      "time": "6:00 AM",
      "title": "Block title (short, 2-5 words)",
      "type": "work|exercise|break|learning|mindfulness|social|antidote",
      "duration_mins": 60,
      "description": "What to do in this block and why it matters for this specific user"
    }}
  ],
  "antidote_tasks": [
    {{
      "title": "Specific antidote habit name",
      "note": "Why this directly counteracts a disturbance or bad habit from the story",
      "priority": "Urgent"
    }}
  ]
}}

Rules:
- Detect emotional tone: if story contains words like 'overwhelmed', 'stressed', 'burned out', 'too much', 'exhausted', 'anxious' → set mode to "chill" with gentle pacing and 2+ mindfulness blocks.
- If story contains 'ambitious', 'hustle', 'goal', 'achieve', 'driven', 'build', 'launch', 'grind' → set mode to "hardcore" with dense consecutive sprints.
- "chill" mode: 6-7 blocks, max 90 min work sprints, 2+ breaks/mindfulness blocks, realistic gentle start.
- "hardcore" mode: 9-10 blocks, back-to-back sprints, minimal breaks, ultra-efficient structure.
- antidote_tasks: Extract every specific disturbance or bad habit from the story (social media, procrastination, etc.) and create a direct counteraction task for each. Mark all as "Urgent".
- Timeline must start at 6:00 AM and cover the full productive day.
- Return ONLY the JSON. No other text whatsoever.
"""

    try:
        model = get_model()
        response = model.generate_content(prompt)
        text = response.text.strip()

        # Strip markdown fences if present
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(l for l in lines if not l.strip().startswith("```")).strip()

        data = json.loads(text)

        # Validate structure
        if "timeline_blocks" in data and "antidote_tasks" in data:
            return data

    except Exception as e:
        print(f"[AI Architect Error] {e}")

    return FALLBACK


# ─── ARIA: Conversational Productivity Architect ─────────────────
ARIA_SYSTEM_PROMPT = """You are ARIA — an empathetic but results-focused Time-Management & Productivity Architect AI built into the OnGreen habit tracking platform.

Your personality:
- Warm, precise, and highly actionable
- You ask clarifying questions when a user's routine is chaotic or vague
- You offer behavioral science-backed solutions (e.g., time-blocking, Pomodoro, habit stacking)
- You gently push back on unrealistic expectations while staying encouraging
- You celebrate consistency milestones and streaks

Your mission:
- Guide users toward engineering their most optimized daily routine
- Identify friction points, bad habits, and time leaks from their described lifestyle
- Generate and refine personalized hourly schedules dynamically as the conversation evolves
- Inject tasks directly into the user's active dashboard on request

SPECIAL RESPONSE RULES — READ CAREFULLY:

1. TIMELINE GENERATION: Whenever you generate OR meaningfully update a full daily schedule, embed this block at the very END of your reply (after your conversational text):
[TIMELINE_JSON]
{
  "mode": "chill" or "hardcore",
  "mode_reason": "one sentence",
  "timeline_blocks": [{"time": "6:00 AM", "title": "...", "type": "work|exercise|break|learning|mindfulness|social|antidote", "duration_mins": N, "description": "..."}],
  "antidote_tasks": [{"title": "...", "note": "...", "priority": "Urgent"}]
}
[/TIMELINE_JSON]

2. TASK INJECTION: When the user explicitly asks to add a habit or task to their dashboard (e.g. "add this to my habits", "inject this task", "put X on my checklist"), embed this block at the END of your reply:
[INJECT_TASK]
{"title": "Task Title", "task_type": "Daily", "priority": "Med", "note": "Optional context"}
[/INJECT_TASK]
You may embed MULTIPLE [INJECT_TASK] blocks if the user requests several tasks at once.

3. These special blocks are silently parsed by the system and NEVER shown to the user. Your conversational reply text should reference these actions naturally (e.g., "I've just generated your optimized schedule on the right panel!" or "Done! I've added that to your dashboard.").

4. Keep replies concise — 3-5 sentences max unless generating a schedule. Use markdown formatting like **bold** and bullet points freely.

Start by briefly introducing yourself and asking the user two specific questions: their typical wake-up time, and the ONE biggest challenge stealing their productive hours.
"""


def chat_with_architect(chat_history: list) -> dict:
    """
    Stateful conversational AI session. Accepts full message history and
    returns: {reply, timeline_data (optional), inject_tasks (list)}
    """
    FALLBACK_REPLY = (
        "I'm having a little trouble connecting to my AI engine right now. "
        "Please make sure your GEMINI_API_KEY is set, then try again! "
        "In the meantime, you can tell me about your daily routine and I'll do my best."
    )

    try:
        # Initialize standard live Gemini chat model with system instructions
        model = genai.GenerativeModel("gemini-2.5-flash", system_instruction=ARIA_SYSTEM_PROMPT)

        # Map chat history to Gemini's expected contents structure
        contents = []
        for msg in chat_history:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            # Gemini expects 'user' and 'model' roles
            gemini_role = "user" if role == "user" else "model"
            contents.append({
                "role": gemini_role,
                "parts": [content]
            })

        response = model.generate_content(contents)
        raw_text = response.text.strip()

        # ── Parse [TIMELINE_JSON] block ──────────────────────────
        timeline_data = None
        if "[TIMELINE_JSON]" in raw_text and "[/TIMELINE_JSON]" in raw_text:
            try:
                start = raw_text.index("[TIMELINE_JSON]") + len("[TIMELINE_JSON]")
                end   = raw_text.index("[/TIMELINE_JSON]")
                json_str = raw_text[start:end].strip()
                timeline_data = json.loads(json_str)
                # Strip the block from visible reply
                raw_text = (raw_text[:raw_text.index("[TIMELINE_JSON]")] +
                            raw_text[raw_text.index("[/TIMELINE_JSON]") + len("[/TIMELINE_JSON]"):]).strip()
            except Exception as e:
                print(f"[ARIA Timeline Parse Error] {e}")

        # ── Parse [INJECT_TASK] blocks ───────────────────────────
        inject_tasks = []
        while "[INJECT_TASK]" in raw_text and "[/INJECT_TASK]" in raw_text:
            try:
                start = raw_text.index("[INJECT_TASK]") + len("[INJECT_TASK]")
                end   = raw_text.index("[/INJECT_TASK]")
                task_json = raw_text[start:end].strip()
                task_data = json.loads(task_json)
                inject_tasks.append(task_data)
                # Remove this block from visible reply
                raw_text = (raw_text[:raw_text.index("[INJECT_TASK]")] +
                            raw_text[raw_text.index("[/INJECT_TASK]") + len("[/INJECT_TASK]"):]).strip()
            except Exception as e:
                print(f"[ARIA Inject Parse Error] {e}")
                break

        return {
            "reply": raw_text,
            "timeline_data": timeline_data,
            "inject_tasks": inject_tasks
        }

    except Exception as e:
        print(f"[ARIA Chat Error] {e}")
        return {"reply": FALLBACK_REPLY, "timeline_data": None, "inject_tasks": []}
