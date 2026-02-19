# Daily Planner App (V1)

A beginner-friendly, Sunsama-inspired daily planner that runs locally on macOS.

## What is implemented in this first slice

- Morning planning foundation (daily date, carryover button)
- Task quick capture:
  - title
  - estimate minutes
  - urgency / importance
  - optional batch tag
  - triage (`today`, `backlog`, `delete`)
  - optional goal link
- Auto-suggested batch tag from title keywords
- Prioritization and batch grouping
- Daily capacity meter (`planned vs available` with 75% cap)
- Basic auto-scheduling into default workday windows
- Keyboard-friendly task board editing (status/estimate/priority/batch/goal)
- Backlog list
- Daily/weekly/monthly review view for completed work
- Two-screen layout:
  - `Planner` for daily execution
  - `Goals & Review` for goal management and intent review
  - `Weekly Intent` for weekly goals, commitments, and capacity checks
- macOS reminder utilities (via `osascript`)
- LaunchAgent templates for login and periodic reminders
- Unit tests for prioritization and scheduling logic

## Project structure

- `app.py` -> Streamlit app UI
- `planner/models.py` -> data models and enums (tasks, goals)
- `planner/storage.py` -> SQLite setup and CRUD operations (tasks, goals, review ranges)
- `planner/prioritization.py` -> scoring and sorting logic
- `planner/scheduler.py` -> scheduling and capacity utilities
- `integrations/outlook_graph.py` -> minimal Graph read/write client
- `system/reminders.py` -> macOS notification helper
- `system/launch_agents/` -> launchd plist templates
- `tests/` -> starter tests

## Step-by-step setup

1) Open a terminal in this folder:

```bash
cd /Users/dqpham/DPLearning/daily_planner_app
```

2) Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

3) Install dependencies:

```bash
pip install -e ".[dev]"
```

4) Run the app:

```bash
streamlit run app.py
```

5) Run tests:

```bash
pytest
```

## Beginner notes: how the app flows

1. App starts and initializes SQLite.
2. You add tasks from the quick form.
3. Tasks are scored by importance and urgency.
4. Capacity meter warns if today is overloaded.
5. Auto-scheduler places tasks into time blocks.
6. Unscheduled tasks move to backlog/tomorrow.
7. You can edit task status/urgency/importance quickly in the task board.

## Outlook integration (current state)

- The app currently supports Graph API calls only when `MS_GRAPH_ACCESS_TOKEN` is set.
- This is intentionally simple for learning.
- Next step is proper OAuth device code flow with token refresh.
- For testing without company token access, enable **Mock Outlook busy windows** in the sidebar.

## LaunchAgents (optional, macOS)

Two templates are provided:

- `system/launch_agents/com.dailyplanner.morning.plist`
- `system/launch_agents/com.dailyplanner.periodic.plist`

Before loading them with `launchctl`, replace:

- `REPLACE_WITH_PROJECT_PATH`

with your full local path.

## Publishing to GitHub

1) Initialize git:

```bash
git init
git add .
git commit -m "Initial daily planner v1 scaffold"
```

2) Create a GitHub repo and push:

```bash
git remote add origin <your-repo-url>
git branch -M main
git push -u origin main
```

## Next implementation milestones

- Proper Outlook OAuth flow (MSAL device code)
- Subtract real Outlook events from free windows
- Mid-day replan prompts and one-click conflict resolution
- End-of-day reflection notes and carryover actions
