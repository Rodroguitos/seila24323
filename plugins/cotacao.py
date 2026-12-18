"""
Exchange rates & crypto prices with alerts when crossing thresholds.
Uses free APIs: exchangerate-api, coingecko. No auth needed.
Integrates with project routines for price alerts.
"""

import requests
from datetime import datetime

PLUGIN = {
    "name": "cotacao",
    "description": (
        "Get live exchange rates (USD, EUR, GBP, BRL, etc.) and crypto prices (BTC, ETH, etc.). "
        "Set price alerts that trigger as a routine when a price crosses a threshold. "
        "Say 'dollar rate', 'bitcoin price', 'euro to real', 'alert me when BTC hits 50000', "
        "or 'ETH above 3000'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'rate', 'crypto', 'set_alert', 'list_alerts'."
            },
            "from_currency": {
                "type": "STRING",
                "description": "Currency code: USD, EUR, GBP, BRL, JPY, etc."
            },
            "to_currency": {
                "type": "STRING",
                "description": "Target currency code."
            },
            "symbol": {
                "type": "STRING",
                "description": "Crypto symbol: BTC, ETH, XRP, SOL, etc."
            },
            "threshold": {
                "type": "STRING",
                "description": "Alert threshold: 'above 50000' or 'below 30000'."
            },
        },
        "required": ["action"],
    },
}


def _get_exchange_rate(from_curr: str, to_curr: str) -> str:
    """Get exchange rate between two currencies."""
    from_curr = from_curr.upper()
    to_curr = to_curr.upper()
    
    try:
        url = f"https://api.exchangerate-api.com/v4/latest/{from_curr}"
        resp = requests.get(url, timeout=5)
        resp.raise_for_status()
        data = resp.json()
        
        rate = data.get("rates", {}).get(to_curr)
        if rate:
            return f"💱 1 {from_curr} = {rate:.4f} {to_curr}"
        else:
            return f"Exchange rate for {to_curr} not available."
    except Exception as e:
        return f"Error fetching rate: {e}"


def _get_crypto_price(symbol: str) -> str:
    """Get cryptocurrency price in USD and BRL."""
    symbol = symbol.upper()
    
    crypto_map = {
        "BTC": "bitcoin", "ETH": "ethereum", "XRP": "ripple",
        "LTC": "litecoin", "SOL": "solana", "USDT": "tether",
        "ADA": "cardano", "DOT": "polkadot", "DOGE": "dogecoin",
    }
    
    if symbol not in crypto_map:
        return f"Crypto '{symbol}' not found. Try: BTC, ETH, SOL, XRP, etc."
    
    try:
        url = f"https://api.coingecko.com/api/v3/simple/price?ids={crypto_map[symbol]}&vs_currencies=usd,brl&include_24hr_change=true"
        resp = requests.get(url, timeout=5)
        resp.raise_for_status()
        data = resp.json().get(crypto_map[symbol], {})
        
        if data:
            price_usd = data.get("usd", "?")
            price_brl = data.get("brl", "?")
            change = data.get("usd_24h_change", "?")
            
            change_str = f"{change:+.2f}%" if isinstance(change, (int, float)) else "?"
            return f"💰 {symbol}\n${price_usd} USD | R${price_brl} BRL\n24h: {change_str}"
        else:
            return f"Could not fetch price for {symbol}."
    except Exception as e:
        return f"Error fetching crypto: {e}"


def _set_price_alert(symbol: str, threshold: str) -> str:
    """Set a price alert (integrates with project routines)."""
    if not symbol or not threshold:
        return "Need crypto symbol and threshold (e.g., 'BTC above 50000')."
    
    try:
        from memory.config_manager import get_plugin_config, save_plugin_config
        
        config = get_plugin_config("cotacao")
        alerts = config.get("alerts", {})
        
        # Parse threshold: "above 50000" or "below 30000"
        parts = threshold.strip().lower().split()
        if len(parts) < 2:
            return "Format: 'above 50000' or 'below 30000'."
        
        condition = parts[0]  # above/below
        try:
            value = float(parts[1])
        except ValueError:
            return f"Invalid price: {parts[1]}"
        
        if condition not in ("above", "below"):
            return "Use 'above' or 'below'."
        
        alert_key = f"{symbol}_{condition}"
        alerts[alert_key] = {"symbol": symbol, "condition": condition, "value": value, "created_at": datetime.now().isoformat()}
        
        config["alerts"] = alerts
        save_plugin_config("cotacao", config)
        
        return f"✓ Alert set: {symbol} {condition} {value}. I'll check daily."
    except Exception as e:
        return f"Error setting alert: {e}"


def _list_alerts() -> str:
    """List active price alerts."""
    try:
        from memory.config_manager import get_plugin_config
        
        config = get_plugin_config("cotacao")
        alerts = config.get("alerts", {})
        
        if not alerts:
            return "No price alerts set."
        
        lines = [f"  • {k}: {v['symbol']} {v['condition']} {v['value']}" for k, v in alerts.items()]
        return "Price alerts:\n" + "\n".join(lines)
    except Exception as e:
        return f"Error listing alerts: {e}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute exchange rate / crypto command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        from_curr = parameters.get("from_currency", "").strip()
        to_curr = parameters.get("to_currency", "").strip()
        symbol = parameters.get("symbol", "").strip()
        threshold = parameters.get("threshold", "").strip()
        
        if action == "rate":
            if not from_curr or not to_curr:
                return outcome.failed("cotacao", "need from_currency and to_currency")
            result = _get_exchange_rate(from_curr, to_curr)
        
        elif action == "crypto":
            if not symbol:
                return outcome.failed("cotacao", "need symbol (BTC, ETH, etc.)")
            result = _get_crypto_price(symbol)
        
        elif action == "set_alert":
            if not symbol or not threshold:
                return outcome.failed("cotacao", "need symbol and threshold")
            result = _set_price_alert(symbol, threshold)
        
        elif action == "list_alerts":
            result = _list_alerts()
        
        else:
            return outcome.failed("cotacao", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("cotacao", action=action)
    
    except Exception as e:
        return outcome.failed("cotacao", str(e))
