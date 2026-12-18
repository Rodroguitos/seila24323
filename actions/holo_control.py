"""actions/holo_control.py — Control the holographic monitor via voice.

Integrates with the HoloWindow to allow voice control of:
- Theme switching
- Scene loading/saving
- Card creation
- Snapshots
- Model loading
- Explosion effect
- Presentation mode
"""


def holo_control(parameters: dict, player=None) -> str:
    """Control the open holo monitor.
    
    Args:
        parameters: Dict with 'action' and optional 'value'
        player: JarvisUI instance (provides thread-safe holo_command method)
        
    Returns:
        Status message
    """
    if player is None:
        return "The holo monitor is not available in this interface."
    
    if not hasattr(player, "holo_command"):
        return "The holo monitor is not available in this interface."
    
    action = str(parameters.get("action", "")).lower().strip()
    value = str(parameters.get("value", "")).strip()
    
    if not action:
        return "Please specify an action (theme, scene, card, snapshot, load_model, explode, present, quality)."
    
    # Send command to HoloWindow (thread-safe via signal)
    try:
        player.holo_command({
            "action": action,
            "value": value,
        })
        return f"Holo command sent: {action}" + (f" ({value})" if value else "")
    except Exception as e:
        return f"Error sending holo command: {str(e)}"


TOOL = {
    "name": "holo_control",
    "description": (
        "Control the open holographic monitor (Holo). "
        "Actions: theme (value=Stark|Reactor|Wanda|Matrix), "
        "scene (value=scene_name), "
        "card (value=message), "
        "snapshot, "
        "load_model (value=model_name), "
        "explode (value=on|off), "
        "present (value=on|off), "
        "quality (value=low|medium|high|ultra). "
        "Example: 'show the reactor with Wanda theme' calls theme(Wanda) then load_model(reactor)."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "Action to perform: theme, scene, card, snapshot, load_model, explode, present, quality",
            },
            "value": {
                "type": "STRING",
                "description": "Argument for the action (e.g., theme name, scene name, card text)",
            },
        },
        "required": ["action"],
    },
    "handler": holo_control,
}
