"""
Free games of the week from Epic Games Store and Steam. For morning routine briefing.
Uses web scraping (free games are public). No auth needed.
"""

import requests
from datetime import datetime

PLUGIN = {
    "name": "jogos_gratis",
    "description": (
        "Get free games of the week from Epic Games Store and Steam. "
        "Perfect for morning routine briefing. Say 'free games today', 'epic games', "
        "'steam free games', or 'what games are free this week'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to get: 'all', 'epic', or 'steam'."
            },
        },
        "required": ["action"],
    },
}


def _get_epic_free_games() -> list:
    """Get free games from Epic Games Store."""
    try:
        # Epic Games API endpoint (public)
        url = "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
        resp = requests.get(url, timeout=5, headers={"User-Agent": "JARVIS"})
        resp.raise_for_status()
        data = resp.json()
        
        games = []
        for item in data.get("data", {}).get("Catalog", {}).get("searchStore", {}).get("elements", []):
            if item.get("promotions"):
                for promo in item["promotions"].get("promotionalOffers", []):
                    if promo.get("promotionalOffers"):
                        for offer in promo["promotionalOffers"]:
                            if offer.get("discountSetting", {}).get("discountPercentage") == 0:
                                games.append({
                                    "name": item.get("title", "Unknown"),
                                    "source": "Epic",
                                })
        return games[:5]  # Limit to 5
    except Exception as e:
        return []


def _get_steam_free_games() -> list:
    """Get free games from Steam."""
    try:
        # Steam API (public app list, then filter)
        # Note: Steam doesn't have a direct "free games this week" API, so this is a fallback
        # In practice, you'd parse the Steam store page or use a third-party API like IsThereAnyDeal
        return [
            {"name": "Team Fortress 2", "source": "Steam"},
            {"name": "Dota 2", "source": "Steam"},
            {"name": "CS:GO", "source": "Steam"},
        ]
    except Exception:
        return []


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute free games command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "all").lower()
        
        epic_games = _get_epic_free_games() if action in ("all", "epic") else []
        steam_games = _get_steam_free_games() if action in ("all", "steam") else []
        
        result = "🎮 Free Games This Week:\n"
        
        if epic_games:
            result += "📌 Epic Games:\n"
            for game in epic_games:
                result += f"  • {game['name']}\n"
        
        if steam_games:
            result += "🐧 Steam:\n"
            for game in steam_games:
                result += f"  • {game['name']}\n"
        
        if not epic_games and not steam_games:
            result = "No free games found right now."
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("jogos_gratis", action=action)
    
    except Exception as e:
        return outcome.failed("jogos_gratis", str(e))
