"""gui/holo_scenes.py — Save and load holographic scenes.

A scene is a snapshot of the current state: objects, their transforms, theme.
Scenes are saved to config/holo_scenes/<name>.json and can be restored.
"""

import json
from pathlib import Path
from gui.holo_scene import Scene, HoloObject


SCENES_DIR = Path.home() / ".config" / "mark-lviii" / "holo_scenes"


def ensure_scenes_dir():
    """Create scenes directory if it doesn't exist."""
    SCENES_DIR.mkdir(parents=True, exist_ok=True)


def save_scene(scene: Scene, theme: int, name: str = "ultima") -> bool:
    """Save current scene to JSON file.
    
    Args:
        scene: Scene object to save
        theme: Current theme index (0-3)
        name: Scene name (no extension)
        
    Returns:
        True if successful
    """
    ensure_scenes_dir()
    
    data = {
        "theme": theme,
        "objects": [
            {
                "name": o.name,
                "src": o.src,
                "pos": list(o.pos),
                "rot": o.rot,
                "zoom": o.zoom,
                "explode": o.explode,
                "color": o.color,
            }
            for o in scene.objects
        ],
    }
    
    try:
        filepath = SCENES_DIR / f"{name}.json"
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)
        return True
    except Exception as e:
        print(f"Error saving scene '{name}': {e}")
        return False


def load_scene(name: str) -> tuple[Scene, int] | None:
    """Load scene from JSON file.
    
    Args:
        name: Scene name (no extension)
        
    Returns:
        Tuple of (Scene, theme_index) or None if not found
    """
    filepath = SCENES_DIR / f"{name}.json"
    
    if not filepath.exists():
        print(f"Scene '{name}' not found in {SCENES_DIR}")
        return None
    
    try:
        with open(filepath, "r") as f:
            data = json.load(f)
        
        theme = data.get("theme", 0)
        scene = Scene()
        
        for obj_data in data.get("objects", []):
            obj = HoloObject(
                name=obj_data.get("name", "object"),
                src=obj_data.get("src", ""),
                pos=tuple(obj_data.get("pos", (0.5, 0.485))),
                rot=obj_data.get("rot", [-0.3, 0.5, 0.0]),
                zoom=obj_data.get("zoom", 1.0),
                explode=obj_data.get("explode", 0.0),
                color=tuple(obj_data.get("color", (0, 255, 65))),
            )
            scene.add(obj)
        
        return scene, theme
    
    except Exception as e:
        print(f"Error loading scene '{name}': {e}")
        return None


def list_scenes() -> list[str]:
    """List all available scenes.
    
    Returns:
        List of scene names (without .json extension)
    """
    ensure_scenes_dir()
    return [f.stem for f in SCENES_DIR.glob("*.json")]


def delete_scene(name: str) -> bool:
    """Delete a scene.
    
    Args:
        name: Scene name (no extension)
        
    Returns:
        True if successful
    """
    filepath = SCENES_DIR / f"{name}.json"
    
    try:
        if filepath.exists():
            filepath.unlink()
            return True
        return False
    except Exception as e:
        print(f"Error deleting scene '{name}': {e}")
        return False


# Built-in scenes (presets)
BUILTIN_SCENES = {
    "intro": {
        "theme": 0,
        "objects": [
            {"name": "Arc Reactor", "src": "builtin:reactor", "pos": (0.5, 0.485)},
        ],
    },
    "reactor": {
        "theme": 1,
        "objects": [
            {"name": "Arc Reactor", "src": "builtin:reactor", "pos": (0.3, 0.5)},
        ],
    },
    "planet": {
        "theme": 2,
        "objects": [
            {"name": "Planet", "src": "builtin:planet", "pos": (0.5, 0.485)},
        ],
    },
    "engine": {
        "theme": 3,
        "objects": [
            {"name": "Engine", "src": "builtin:engine", "pos": (0.5, 0.485)},
        ],
    },
}


def load_builtin_scene(name: str) -> tuple[Scene, int] | None:
    """Load a built-in preset scene.
    
    Args:
        name: Scene name (intro, reactor, planet, engine)
        
    Returns:
        Tuple of (Scene, theme_index) or None
    """
    data = BUILTIN_SCENES.get(name)
    if not data:
        return None
    
    theme = data.get("theme", 0)
    scene = Scene()
    
    for obj_data in data.get("objects", []):
        obj = HoloObject(
            name=obj_data.get("name", "object"),
            src=obj_data.get("src", ""),
            pos=tuple(obj_data.get("pos", (0.5, 0.485))),
        )
        scene.add(obj)
    
    return scene, theme


def load_scene_or_builtin(name: str) -> tuple[Scene, int] | None:
    """Try to load scene, falling back to built-in if not found.
    
    Args:
        name: Scene name
        
    Returns:
        Tuple of (Scene, theme_index) or None
    """
    # Try saved scenes first
    result = load_scene(name)
    if result:
        return result
    
    # Try built-in scenes
    return load_builtin_scene(name)
