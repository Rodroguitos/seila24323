"""
Video player: play/pause, seek, subtitles, fullscreen, speed control.
"""

import subprocess
import json
from pathlib import Path

PLUGIN = {
    "name": "video",
    "description": (
        "Video player controls: play/pause, seek, speed (0.5x-2x), subtitles, fullscreen. "
        "Say 'play video', 'pause', 'go to 2:30', 'speed 1.5x', 'toggle subtitles' or 'fullscreen'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "play, pause, seek, speed, subtitles, fullscreen, volume.",
            },
            "value": {
                "type": "STRING",
                "description": "Time (HH:MM:SS or M:SS), speed multiplier (0.5-2), or volume (0-100).",
            },
            "file_path": {
                "type": "STRING",
                "description": "Path to video file (optional, for opening a file).",
            },
        },
        "required": ["action"],
    },
}


def _get_active_player() -> str:
    """Detect active video player (mpv, vlc, ffplay, etc)."""
    players = ["mpv", "vlc", "ffplay"]
    for player in players:
        result = subprocess.run(["pgrep", "-f", player], capture_output=True)
        if result.returncode == 0:
            return player
    return None


def _mpv_control(action: str, value: str = None) -> str:
    """Control mpv player via socket/IPC."""
    try:
        socket_path = Path.home() / ".config/mpv/mpvsocket"
        
        commands = {
            "play": '{"command": ["set", "pause", false]}',
            "pause": '{"command": ["set", "pause", true]}',
            "toggle": '{"command": ["cycle", "pause"]}',
        }
        
        if action == "seek" and value:
            # Parse time format: HH:MM:SS or MM:SS or just seconds
            try:
                parts = value.split(":")
                if len(parts) == 3:
                    seconds = int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
                elif len(parts) == 2:
                    seconds = int(parts[0]) * 60 + int(parts[1])
                else:
                    seconds = int(parts[0])
                cmd = f'{{"command": ["seek", {seconds}, "absolute"]}}'
            except (ValueError, IndexError):
                return "Invalid time format"
        
        elif action == "speed" and value:
            try:
                speed = float(value)
                speed = max(0.25, min(2.0, speed))
                cmd = f'{{"command": ["set", "speed", {speed}]}}'
            except ValueError:
                return "Invalid speed value"
        
        elif action == "volume" and value:
            try:
                vol = int(value)
                vol = max(0, min(100, vol))
                cmd = f'{{"command": ["set", "volume", {vol}]}}'
            except ValueError:
                return "Invalid volume"
        
        elif action == "subtitles":
            cmd = '{"command": ["cycle", "sub"]}'
        
        elif action == "fullscreen":
            cmd = '{"command": ["cycle", "fullscreen"]}'
        
        elif action in commands:
            cmd = commands[action]
        
        else:
            return "Action not supported"
        
        if socket_path.exists():
            with open(socket_path, "w") as sock:
                sock.write(cmd + "\n")
            return f"✓ {action}"
        else:
            return "mpv not running or socket not found"
    
    except Exception as e:
        return f"mpv control error: {str(e)}"


def _play_file(file_path: str) -> str:
    """Open and play a video file."""
    try:
        path = Path(file_path).expanduser().resolve()
        if not path.exists():
            return f"File not found: {file_path}"
        
        if not path.suffix.lower() in ['.mp4', '.mkv', '.avi', '.mov', '.webm', '.flv', '.m3u8']:
            return f"Unsupported format: {path.suffix}"
        
        # Use mpv as default player
        subprocess.Popen(["mpv", str(path)])
        return f"▶️ Playing: {path.name}"
    
    except FileNotFoundError:
        return "mpv not found. Install with: sudo apt install mpv"
    except Exception as e:
        return f"Error opening file: {str(e)}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute video command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        value = parameters.get("value", "").strip()
        file_path = parameters.get("file_path", "").strip()
        
        if not action:
            return outcome.failed("video", "need action")
        
        if file_path:
            result = _play_file(file_path)
        else:
            result = _mpv_control(action, value)
        
        if player:
            try:
                player.write_log(f"🎬 {result}")
            except Exception:
                pass
        
        return outcome.done("video", action=action)
    
    except Exception as e:
        return outcome.failed("video", str(e))
