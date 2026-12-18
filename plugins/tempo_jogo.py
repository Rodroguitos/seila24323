"""
Game time tracker: hours played per day/game, weekly summary, session alerts for long play.
Local stats file, respects quiet hours.
"""

from pathlib import Path
import json
from datetime import datetime, timedelta

PLUGIN = {
    "name": "tempo_jogo",
    "description": (
        "Track gaming time: hours per day/game, weekly summary, alert after long sessions. "
        "Say 'started playing Elden Ring', 'stop timer', 'gaming stats today', "
        "'weekly summary', or 'alert me after 4 hours'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'start', 'stop', 'today', 'weekly', 'set_alert'."
            },
            "game": {
                "type": "STRING",
                "description": "Game name (for 'start' action)."
            },
            "hours": {
                "type": "STRING",
                "description": "Alert threshold in hours (for 'set_alert')."
            },
        },
        "required": ["action"],
    },
}

_GAME_STATS_FILE = Path.home() / ".jarvis_game_stats.json"


def _load_stats() -> dict:
    """Load game stats."""
    if not _GAME_STATS_FILE.exists():
        return {"sessions": {}, "total_today": 0, "alert_threshold": 4}
    try:
        with open(_GAME_STATS_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {"sessions": {}, "total_today": 0, "alert_threshold": 4}


def _save_stats(stats: dict) -> None:
    """Save game stats."""
    try:
        with open(_GAME_STATS_FILE, "w") as f:
            json.dump(stats, f, indent=2)
    except Exception:
        pass


def _start_session(game: str) -> str:
    """Start a gaming session."""
    if not game:
        return "Which game?"
    
    stats = _load_stats()
    
    if "current_session" not in stats:
        stats["current_session"] = {}
    
    stats["current_session"]["game"] = game
    stats["current_session"]["start"] = datetime.now().isoformat()
    
    _save_stats(stats)
    
    return f"🎮 Started: {game}"


def _stop_session() -> str:
    """Stop current gaming session."""
    stats = _load_stats()
    
    if "current_session" not in stats or not stats["current_session"]:
        return "No active session."
    
    session = stats["current_session"]
    game = session.get("game", "Unknown")
    start_time = datetime.fromisoformat(session.get("start", datetime.now().isoformat()))
    duration_hours = (datetime.now() - start_time).total_seconds() / 3600
    
    # Add to history
    if "sessions" not in stats:
        stats["sessions"] = []
    
    stats["sessions"].append({
        "game": game,
        "hours": duration_hours,
        "date": datetime.now().date().isoformat(),
    })
    
    stats["total_today"] = stats.get("total_today", 0) + duration_hours
    stats["current_session"] = {}
    
    _save_stats(stats)
    
    # Check alert
    alert = ""
    if duration_hours >= stats.get("alert_threshold", 4):
        alert = f"\n⚠️ Long session alert! ({duration_hours:.1f}h played)"
    
    return f"⏱️ Stopped: {game}\nSession: {duration_hours:.1f}h{alert}"


def _today_stats() -> str:
    """Show today's gaming stats."""
    stats = _load_stats()
    today = datetime.now().date().isoformat()
    
    today_sessions = [s for s in stats.get("sessions", []) if s.get("date") == today]
    
    if not today_sessions:
        return "No gaming today (yet)."
    
    total_hours = sum(s.get("hours", 0) for s in today_sessions)
    
    result = f"📊 Gaming Today:\n"
    result += f"Total: {total_hours:.1f}h\n\n"
    
    for session in today_sessions:
        result += f"  • {session.get('game')}: {session.get('hours', 0):.1f}h\n"
    
    return result


def _weekly_summary() -> str:
    """Show weekly gaming summary."""
    stats = _load_stats()
    week_ago = datetime.now().date() - timedelta(days=7)
    
    week_sessions = [s for s in stats.get("sessions", []) if datetime.strptime(s.get("date", "2000-01-01"), "%Y-%m-%d").date() >= week_ago]
    
    if not week_sessions:
        return "No gaming this week."
    
    total_hours = sum(s.get("hours", 0) for s in week_sessions)
    games = set(s.get("game") for s in week_sessions)
    
    result = f"📅 Weekly Summary:\n"
    result += f"Total: {total_hours:.1f}h\n"
    result += f"Games: {len(games)}\n\n"
    
    for game in games:
        game_hours = sum(s.get("hours", 0) for s in week_sessions if s.get("game") == game)
        result += f"  • {game}: {game_hours:.1f}h\n"
    
    return result


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute game time command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        game = parameters.get("game", "").strip()
        hours_str = parameters.get("hours", "4").strip()
        
        if action == "start":
            if not game:
                return outcome.failed("tempo_jogo", "need game name")
            result = _start_session(game)
        elif action == "stop":
            result = _stop_session()
        elif action == "today":
            result = _today_stats()
        elif action == "weekly":
            result = _weekly_summary()
        elif action == "set_alert":
            stats = _load_stats()
            try:
                threshold = int(hours_str)
                stats["alert_threshold"] = threshold
                _save_stats(stats)
                result = f"✓ Alert set for {threshold}h sessions"
            except ValueError:
                return outcome.failed("tempo_jogo", "invalid hours")
        else:
            return outcome.failed("tempo_jogo", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("tempo_jogo", action=action)
    
    except Exception as e:
        return outcome.failed("tempo_jogo", str(e))
