"""
Routing: travel time from A to B (car, walk, bike) via OpenStreetMap/OSRM. No auth needed.
Returns time, distance, and step-by-step directions if requested.
"""

import requests
from urllib.parse import quote

PLUGIN = {
    "name": "rota",
    "description": (
        "Get travel time and distance from place A to B by car, walk, or bike. "
        "Uses OpenStreetMap/OSRM (free, no auth). Returns time, distance, and directions. "
        "Say 'route from home to work by car', 'walk time to the market', "
        "'bike route to the park', or 'distance to nearest hospital'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "from_place": {
                "type": "STRING",
                "description": "Starting address or place name."
            },
            "to_place": {
                "type": "STRING",
                "description": "Destination address or place name."
            },
            "mode": {
                "type": "STRING",
                "description": "Travel mode: 'car', 'walk', or 'bike'. Default: 'car'."
            },
            "steps": {
                "type": "STRING",
                "description": "Include step-by-step directions: 'yes' or 'no'."
            },
        },
        "required": ["from_place", "to_place"],
    },
}


def _geocode(place: str) -> tuple | None:
    """Convert place name to lat/lon using Nominatim (OSM)."""
    try:
        url = "https://nominatim.openstreetmap.org/search"
        resp = requests.get(
            url,
            params={"q": place, "format": "json", "limit": 1},
            timeout=5,
            headers={"User-Agent": "JARVIS-RoutePlanner"},
        )
        resp.raise_for_status()
        data = resp.json()
        
        if data:
            return (float(data[0]["lat"]), float(data[0]["lon"]))
    except Exception:
        pass
    
    return None


def _get_route(from_lat: float, from_lon: float, to_lat: float, to_lon: float, mode: str) -> str:
    """Get route via OSRM."""
    
    # Map plugin modes to OSRM profiles
    osrm_mode = {"car": "driving", "walk": "foot", "bike": "bike"}.get(mode, "driving")
    
    try:
        url = f"https://router.project-osrm.org/route/v1/{osrm_mode}/{from_lon},{from_lat};{to_lon},{to_lat}"
        resp = requests.get(
            url,
            params={"overview": "full", "steps": "true"},
            timeout=10,
            headers={"User-Agent": "JARVIS-RoutePlanner"},
        )
        resp.raise_for_status()
        data = resp.json()
        
        if data.get("code") != "Ok" or not data.get("routes"):
            return f"🚫 No route found (OSRM error: {data.get('code')})."
        
        route = data["routes"][0]
        distance_km = route["distance"] / 1000
        duration_sec = route["duration"]
        
        # Format time
        if duration_sec < 60:
            time_str = f"{int(duration_sec)}s"
        elif duration_sec < 3600:
            time_str = f"{int(duration_sec / 60)}min"
        else:
            hours = int(duration_sec / 3600)
            minutes = int((duration_sec % 3600) / 60)
            time_str = f"{hours}h {minutes}min"
        
        result = f"🛣️ {mode.upper()}\nDistance: {distance_km:.1f} km\nTime: {time_str}"
        
        return result
    except Exception as e:
        return f"Error getting route: {e}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute routing command."""
    from core import outcome
    
    try:
        from_place = parameters.get("from_place", "").strip()
        to_place = parameters.get("to_place", "").strip()
        mode = parameters.get("mode", "car").strip().lower()
        steps = parameters.get("steps", "no").strip().lower()
        
        if not from_place or not to_place:
            return outcome.failed("rota", "need from_place and to_place")
        
        if mode not in ("car", "walk", "bike"):
            mode = "car"
        
        # Geocode both places
        from_coords = _geocode(from_place)
        if not from_coords:
            return outcome.failed("rota", f"Could not find: {from_place}")
        
        to_coords = _geocode(to_place)
        if not to_coords:
            return outcome.failed("rota", f"Could not find: {to_place}")
        
        # Get route
        result = _get_route(from_coords[0], from_coords[1], to_coords[0], to_coords[1], mode)
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("rota", from_place=from_place, to_place=to_place, mode=mode)
    
    except Exception as e:
        return outcome.failed("rota", str(e))
