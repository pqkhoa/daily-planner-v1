from __future__ import annotations

import subprocess


def send_mac_notification(title: str, message: str) -> None:
    """
    Uses AppleScript through osascript to trigger native macOS notifications.
    """
    script = f'display notification "{message}" with title "{title}"'
    subprocess.run(["osascript", "-e", script], check=False)


def morning_planning_reminder() -> None:
    send_mac_notification(
        title="Daily Planner",
        message="Good morning! Take 5 minutes to plan your day.",
    )


def periodic_progress_reminder() -> None:
    send_mac_notification(
        title="Daily Planner",
        message="Quick check-in: are your top tasks still realistic for today?",
    )


def break_reminder() -> None:
    send_mac_notification(
        title="Daily Planner",
        message="Ready for a short break? Rest now, focus better later.",
    )
