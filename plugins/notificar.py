"""
Notifications: send alerts to phone via ntfy.sh and Telegram Bot API.
No auth needed for ntfy (serverless); Telegram needs bot token (optional, via config).
"""

import requests
from datetime import datetime

PLUGIN = {
    "name": "notificar",
    "description": (
        "Send notifications to your phone via ntfy.sh (no auth) or Telegram Bot (optional). "
        "Also attach results of background tasks to notifications. "
        "Say 'notify me about X', 'send telegram message', or use in task completion hooks."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'ntfy', 'telegram', or 'webhook'."
            },
            "title": {
                "type": "STRING",
                "description": "Notification title."
            },
            "message": {
                "type": "STRING",
                "description": "Notification body."
            },
            "channel": {
                "type": "STRING",
                "description": "ntfy channel name (default: your_username or jarvis)."
            },
        },
        "required": ["action", "title", "message"],
    },
}


def _send_ntfy(title: str, message: str, channel: str = "jarvis") -> str:
    """Send notification via ntfy.sh (serverless, no auth)."""
    try:
        # ntfy.sh is a free notification service
        url = f"https://ntfy.sh/{channel}"
        resp = requests.post(
            url,
            headers={
                "Title": title[:100],
                "Tags": "bell",
            },
            data=message[:1024],
            timeout=5,
        )
        resp.raise_for_status()
        return f"✓ Sent to ntfy.sh channel: {channel}"
    except Exception as e:
        return f"ntfy error: {e}"


def _send_telegram(title: str, message: str) -> str:
    """Send notification via Telegram Bot API (requires token)."""
    try:
        from memory.config_manager import get_plugin_config
        
        config = get_plugin_config("notificar")
        bot_token = config.get("telegram_bot_token", "").strip()
        chat_id = config.get("telegram_chat_id", "").strip()
        
        if not bot_token or not chat_id:
            return "Telegram not configured. Set telegram_bot_token and telegram_chat_id in PLUGIN SETTINGS."
        
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        text = f"<b>{title}</b>\n{message}"
        
        resp = requests.post(
            url,
            json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
            timeout=5,
        )
        resp.raise_for_status()
        return f"✓ Sent to Telegram"
    except Exception as e:
        return f"Telegram error: {e}"


def _send_webhook(title: str, message: str) -> str:
    """Send to custom webhook (Discord/Slack/etc via URL in config)."""
    try:
        from memory.config_manager import get_plugin_config
        
        config = get_plugin_config("notificar")
        webhook_url = config.get("webhook_url", "").strip()
        
        if not webhook_url:
            return "Webhook URL not configured in PLUGIN SETTINGS."
        
        # Generic webhook format (works with Discord, Slack, etc.)
        resp = requests.post(
            webhook_url,
            json={"title": title, "text": message, "timestamp": datetime.now().isoformat()},
            timeout=5,
        )
        resp.raise_for_status()
        return f"✓ Sent to webhook"
    except Exception as e:
        return f"Webhook error: {e}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute notification command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        title = parameters.get("title", "Notification").strip()
        message = parameters.get("message", "").strip()
        channel = parameters.get("channel", "jarvis").strip()
        
        if not title or not message:
            return outcome.failed("notificar", "need title and message")
        
        if action == "ntfy":
            result = _send_ntfy(title, message, channel)
        elif action == "telegram":
            result = _send_telegram(title, message)
        elif action == "webhook":
            result = _send_webhook(title, message)
        else:
            return outcome.failed("notificar", f"unknown action: {action}")
        
        if "error" in result.lower() or "not configured" in result.lower():
            return outcome.failed("notificar", result)
        
        return outcome.done("notificar", action=action, channel=channel)
    
    except Exception as e:
        return outcome.failed("notificar", str(e))
