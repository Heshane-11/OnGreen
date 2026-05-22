import requests
from datetime import date, timedelta

BASE_URL = "http://127.0.0.1:8000/api"

def test_api():
    print("--- STARTING API ENDPOINT TESTS (PHASE 2) ---")
    today_str = date.today().isoformat()
    
    # 1. Trigger Reset
    print("\n1. Testing POST /logs/trigger-reset...")
    payload = {"client_today": today_str}
    r = requests.post(f"{BASE_URL}/logs/trigger-reset", json=payload)
    print(f"Status: {r.status_code}, Response: {r.json()}")
    assert r.status_code == 200
    assert r.json()["status"] == "success"

    # 2. Get Profile & Shields
    print("\n2. Testing GET /api/profile...")
    r = requests.get(f"{BASE_URL}/profile")
    print(f"Status: {r.status_code}, Response: {r.json()}")
    assert r.status_code == 200
    assert "streak_shields" in r.json()
    initial_shields = r.json()["streak_shields"]

    # 3. Verify Shield count and trigger-reset return format
    print("\n3. Testing trigger-reset response fields...")
    payload = {"client_today": today_str}
    r = requests.post(f"{BASE_URL}/logs/trigger-reset", json=payload)
    print(f"Status: {r.status_code}, Response: {r.json()}")
    assert r.status_code == 200
    assert "shields_earned" in r.json()
    assert "current_streak" in r.json()

    # 4. Create Timeline Task
    print("\n4. Testing POST /tasks (Timeline)...")
    payload = {
        "task_type": "Timeline",
        "title": "API Timeline Project",
        "note": "Testing milestones",
        "priority": "Urgent",
        "date": today_str,
        "start_date": today_str,
        "end_date": (date.today() + timedelta(days=10)).isoformat()
    }
    r = requests.post(f"{BASE_URL}/tasks", json=payload)
    print(f"Status: {r.status_code}, Response: {r.json()}")
    assert r.status_code == 200
    timeline_id = r.json()["id"]

    # 5. Create Milestone
    print(f"\n5. Testing POST /tasks/{timeline_id}/milestones...")
    payload = {
        "title": "Sub task 1"
    }
    r = requests.post(f"{BASE_URL}/tasks/{timeline_id}/milestones", json=payload)
    print(f"Status: {r.status_code}, Response: {r.json()}")
    assert r.status_code == 200
    assert r.json()["title"] == "Sub task 1"
    assert r.json()["is_completed"] is False
    milestone_id = r.json()["id"]

    # 6. Toggle Milestone Completion
    print(f"\n6. Testing PATCH /milestones/{milestone_id} (Toggle Complete)...")
    r = requests.patch(f"{BASE_URL}/milestones/{milestone_id}", json={"is_completed": True})
    print(f"Status: {r.status_code}, Response: {r.json()}")
    assert r.status_code == 200
    assert r.json()["is_completed"] is True

    # 7. Get Task (check nested milestones and recalculation)
    print(f"\n7. Verifying Task completion auto-recalculated...")
    r = requests.get(f"{BASE_URL}/tasks?task_date={today_str}")
    tasks = r.json()
    timeline_task = next(t for t in tasks if t["id"] == timeline_id)
    print(f"Timeline Task Completed: {timeline_task['completed_status']}")
    assert timeline_task["completed_status"] is True  # Since the only milestone was completed
    assert len(timeline_task["milestones"]) == 1

    # 8. Fetch Analytics
    print("\n8. Testing GET /api/analytics...")
    r = requests.get(f"{BASE_URL}/analytics")
    print(f"Status: {r.status_code}, Response: {r.json()}")
    assert r.status_code == 200
    assert "priority_rates" in r.json()
    assert "weekly_activity" in r.json()
    assert "log_counts" in r.json()

    # 9. Test AI Architect Timeline Endpoint
    print("\n9. Testing POST /api/ai/architect-timeline...")
    payload = {
        "story": "I am feeling extremely overwhelmed by my work. I have 10 meetings everyday, and I keep doom scrolling on TikTok for hours at night instead of sleeping. I want to build a fitness habit but I don't have energy."
    }
    r = requests.post(f"{BASE_URL}/ai/architect-timeline", json=payload)
    print(f"Status: {r.status_code}, Response Keys: {list(r.json().keys()) if r.status_code == 200 else r.text}")
    assert r.status_code == 200
    res_data = r.json()
    assert "mode" in res_data
    assert "timeline_blocks" in res_data
    assert "antidote_tasks" in res_data
    assert "injected_tasks" in res_data
    print(f"Mode chosen: {res_data['mode']}")
    print(f"Antidote tasks generated & injected: {res_data['injected_tasks']}")

    # 9b. Test AI Architect Chat Endpoint
    print("\n9b. Testing POST /api/ai/architect-chat...")
    chat_payload = {
        "chat_history": [
            {"role": "user", "content": "Hi ARIA, I am wake up at 8:00 AM. My biggest challenge is scrolling on Reddit."},
            {"role": "assistant", "content": "Understood. That is a common time leak. Let's start with a gentle work session. Tell me, do you want to add a Reddit antidote task to your checklist?"},
            {"role": "user", "content": "Yes, please add the 'Reddit digital detox' task to my dashboard."}
        ]
    }
    r = requests.post(f"{BASE_URL}/ai/architect-chat", json=chat_payload)
    print(f"Status: {r.status_code}, Response Keys: {list(r.json().keys()) if r.status_code == 200 else r.text}")
    assert r.status_code == 200
    chat_res = r.json()
    assert "reply" in chat_res
    assert "inject_tasks" in chat_res
    assert "injected_count" in chat_res
    print(f"ARIA reply: {chat_res['reply']}")
    print(f"Tasks injected count: {chat_res['injected_count']}")

    # 10. Clean up (Delete test tasks and milestones via cascade)
    print("\n10. Cleaning up Timeline Task...")
    r = requests.delete(f"{BASE_URL}/tasks/{timeline_id}")
    print(f"Deleted {timeline_id}: {r.status_code}")
    assert r.status_code == 204

    # Delete the injected antidote tasks to avoid cluttering test database
    for task_title in res_data["injected_tasks"]:
        # Find task ID first
        tasks_res = requests.get(f"{BASE_URL}/tasks?task_date={today_str}")
        for t in tasks_res.json():
            if t["title"] == task_title:
                requests.delete(f"{BASE_URL}/tasks/{t['id']}")
                print(f"Cleaned up antidote task: {task_title}")

    # Delete any tasks injected by chat test
    for task_data in chat_res.get("inject_tasks", []):
        task_title = task_data.get("title")
        tasks_res = requests.get(f"{BASE_URL}/tasks?task_date={today_str}")
        for t in tasks_res.json():
            if t["title"] == task_title:
                requests.delete(f"{BASE_URL}/tasks/{t['id']}")
                print(f"Cleaned up chat injected task: {task_title}")

    print("\n--- ALL API ENDPOINT TESTS (PHASE 2) PASSED SUCCESSFULLY! ---")

if __name__ == "__main__":
    test_api()
