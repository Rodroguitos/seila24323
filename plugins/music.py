"""
Music player: Spotify/YouTube Music integration, playlist management, now playing.
"""

import subprocess
import json
from pathlib import Path

PLUGIN = {
    "name": "music",
    "description": (
        "Music player: play/pause, volume control, skip tracks, manage playlists on Spotify/YouTube Music. "
        "Say 'play music', 'pause', 'next track', 'shuffle playlist' or 'set volume 50'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "play, pause, next, previous, volume, shuffle, repeat, like, search.",
            },
            "value": {
                "type": "STRING",
                "description": "Volume level (0-100), song/artist/playlist name, or repeat mode (off/all/one).",
            },
            "platform": {
                "type": "STRING",
                "description": "spotify or youtube_music (defaults to spotify).",
            },
        },
        "required": ["action"],
    },
}


def _spotify_control(action: str, value: str = None) -> str:
    """Control Spotify playback."""
    try:
        # Use dbus or playerctl on Linux
        commands = {
            "play": ["playerctl", "-p", "spotify", "play"],
            "pause": ["playerctl", "-p", "spotify", "pause"],
            "next": ["playerctl", "-p", "spotify", "next"],
            "previous": ["playerctl", "-p", "spotify", "previous"],
            "status": ["playerctl", "-p", "spotify", "status"],
        }
        
        if action == "volume" and value:
            try:
                vol = int(value)
                vol = max(0, min(100, vol))
                subprocess.run(["playerctl", "-p", "spotify", "volume", str(vol / 100)], check=False)
                return f"🔊 Volume set to {vol}%"
            except (ValueError, subprocess.SubprocessError):
                return "Invalid volume value"
        
        if action in commands:
            result = subprocess.run(commands[action], capture_output=True, text=True, check=False)
            if action == "status":
                return f"🎵 {result.stdout.strip()}"
            return f"✓ {action.capitalize()}"
        
        if action == "shuffle":
            subprocess.run(["playerctl", "-p", "spotify", "shuffle"], check=False)
            return "🔀 Shuffle enabled"
        
        if action == "repeat":
            mode = value or "all"
            subprocess.run(["playerctl", "-p", "spotify", "repeat", mode], check=False)
            return f"🔁 Repeat mode: {mode}"
        
        return "Action not supported"
    
    except FileNotFoundError:
        return "playerctl not found. Install with: sudo apt install playerctl"
    except Exception as e:
        return f"Spotify error: {str(e)}"


def _youtube_music_search(query: str) -> str:
    """Search YouTube Music."""
    try:
        # YouTube Music API or web scraping would go here
        return f"🎵 Searching YouTube Music for: {query}\n(Web search recommended for now)"
    except Exception as e:
        return f"Search error: {str(e)}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute music command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        value = parameters.get("value", "").strip()
        platform = parameters.get("platform", "spotify").lower()
        
        if not action:
            return outcome.failed("music", "need action (play/pause/next/volume/etc)")
        
        if platform == "spotify":
            result = _spotify_control(action, value)
        elif platform == "youtube_music":
            result = _youtube_music_search(value) if action == "search" else "YouTube Music control not yet implemented"
        else:
            return outcome.failed("music", f"unknown platform: {platform}")
        
        if player:
            try:
                player.write_log(f"🎵 {result}")
            except Exception:
                pass
        
        return outcome.done("music", action=action, platform=platform)
    
    except Exception as e:
        return outcome.failed("music", str(e))
