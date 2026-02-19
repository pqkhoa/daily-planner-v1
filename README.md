# Daily Planner (V1)

A local-first daily planning app for macOS inspired by ritual-driven planning tools.

## Features

- Daily task capture with estimates, urgency/importance, triage, goal linking
- Keyboard-first task board for quick status updates
- Batch-tag suggestion based on task title keywords
- Capacity tracking (`planned`, `available`, `cap`)
- Auto-scheduling into free windows
- Mid-day replan shortcuts (defer, split, move to tomorrow)
- Weekly intent planning and goals/review screens
- Backlog rollover between days

## Quickstart

```bash
cd daily_planner_app
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
streamlit run app.py
```

Run tests:

```bash
pytest
```

## Project Structure

- `app.py` - Streamlit UI and main workflows
- `planner/` - models, scoring, scheduling, SQLite storage
- `integrations/` - Outlook Graph client helpers
- `system/` - macOS reminders and launch agent scripts
- `tests/` - unit tests for prioritization and scheduling logic

## Outlook Integration

- Set `MS_GRAPH_ACCESS_TOKEN` in `.env` to use real Outlook calendar data.
- For local testing without a company token, enable **Mock Outlook busy windows** in the sidebar.

## LaunchAgents (Optional, macOS)

Templates:

- `system/launch_agents/com.dailyplanner.morning.plist`
- `system/launch_agents/com.dailyplanner.periodic.plist`

Replace `REPLACE_WITH_PROJECT_PATH` before loading with `launchctl`.

## Public Repo Notes

- No credentials are committed.
- Local artifacts (`.venv`, `daily_planner.db`, `.env`) are ignored.
- CI runs tests on pull requests and pushes.

## Roadmap

- OAuth device flow for Outlook token retrieval
- Bi-directional calendar event sync
- Smarter task recommendations for weekly intent alignment
