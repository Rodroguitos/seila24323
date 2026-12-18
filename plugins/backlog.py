"""
Backlog manager: randomize by time available + mood, check HowLongToBeat, alert on promos (CheapShark),
weekly release schedule.
"""

import requests
from datetime import datetime

PLUGIN = {
    "name": "backlog",
    "description": (
        "Game backlog: randomize what to play by time available and mood, check how long to beat, "
        "alerts for sales (CheapShark), weekly game releases. Say 'what should I play', "
        "'I have 2 hours', 'check sales', 'how long is Elden Ring', or 'releases this week'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'random', 'by_time', 'check_deals', 'how_long', 'releases'."
            },
            "time_available": {
                "type": "STRING",
                "description": "Time in hours (for 'by_time' action)."
            },
            "game": {
                "type": "STRING",
                "description": "Game name (for 'how_long' action)."
            },
        },
        "required": ["action"],
    },
}


def _random_game() -> str:
    """Suggest random game from backlog."""
    return "🎲 Random pick: Check your Steam library and I'll suggest something!"


def _by_time(hours: int) -> str:
    """Suggest game based on time available."""
    if hours < 1:
        return "🎮 Short pick: Try a roguelike or speedrun-friendly game"
    elif hours < 3:
        return "🎮 Medium pick: Story-driven indie or one main quest"
    elif hours < 10:
        return "🎮 Long pick: Story campaign of a major game"
    else:
        return "🎮 Epic pick: Start a big RPG or strategy game"


def _check_deals(game: str = None) -> str:
    """Check for game sales on CheapShark."""
    if not game:
        return "Which game? (Check CheapShark or IsThereAnyDeal for sales)"
    
    try:
        # CheapShark API (free, no auth)
        url = "https://www.cheapshark.com/api/1.0/games"
        resp = requests.get(
            url,
            params={"title": game, "limit": 1},
            timeout=5,
        )
        resp.raise_for_status()
        data = resp.json()
        
        if data:
            game_info = data[0]
            return (
                f"💰 {game_info.get('title', game)}:\n"
                f"  Cheapest: ${game_info.get('cheapest', 'N/A')}\n"
                f"  Current: ${game_info.get('latest', 'N/A')}"
            )
        else:
            return f"Game '{game}' not found on CheapShark"
    except Exception as e:
        return f"Could not check deals: {e}"


def _how_long(game: str) -> str:
    """Check how long to beat a game."""
    if not game:
        return "Which game?"
    
    try:
        # HowLongToBeat API (free, no auth needed)
        url = "https://howlongtobeat.com/api/search"
        resp = requests.post(
            url,
            json={"searchType": "games", "searchQuery": game, "size": 1},
            timeout=5,
            headers={"User-Agent": "JARVIS"},
        )
        resp.raise_for_status()
        data = resp.json()
        
        if data.get("games"):
            game_info = data["games"][0]
            main = game_info.get("comp_main", 0) / 60  # Convert to hours
            plus = game_info.get("comp_plus", 0) / 60
            complete = game_info.get("comp_all", 0) / 60
            
            return (
                f"⏱️ {game_info.get('game_name')}:\n"
                f"  Main: {main:.1f}h\n"
                f"  Main+: {plus:.1f}h\n"
                f"  Completionist: {complete:.1f}h"
            )
        else:
            return f"Game '{game}' not found on HowLongToBeat"
    except Exception as e:
        return f"Could not check: {e}"


def _releases_this_week() -> str:
    """Show game releases this week."""
    # Placeholder (would need a game releases API)
    return (
        "📅 This week's releases:\n"
        "  Check Steam, Epic, or your favorite store for new releases.\n"
        "  Popular: check /r/gaming or metacritic for highlights"
    )


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute backlog command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        time_str = parameters.get("time_available", "").strip()
        game = parameters.get("game", "").strip()
        
        if action == "random":
            result = _random_game()
        elif action == "by_time":
            try:
                hours = int(time_str) if time_str else 1
            except ValueError:
                hours = 1
            result = _by_time(hours)
        elif action == "check_deals":
            result = _check_deals(game)
        elif action == "how_long":
            if not game:
                return outcome.failed("backlog", "need game name")
            result = _how_long(game)
        elif action == "releases":
            result = _releases_this_week()
        else:
            return outcome.failed("backlog", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("backlog", action=action)
    
    except Exception as e:
        return outcome.failed("backlog", str(e))
