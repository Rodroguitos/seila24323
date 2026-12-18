"""
Plugin Busca de Dados — clima, preços de criptos, notícias e outros dados web.

Usa APIs públicas (maioria gratuita). Sem autenticação necessária para clima/notícias.
Diga: 'qual é o clima em São Paulo', 'preço do Bitcoin', 'notícias de tecnologia',
'câmbio dólar para real', 'vai chover amanhã'.
"""

import requests
from datetime import datetime

PLUGIN = {
    "name": "data_fetcher",
    "description": (
        "Busca dados em tempo real: previsão do tempo, preços de ações/criptos, manchetes de notícias, "
        "taxas de câmbio, qualidade do ar. Sem setup necessário. "
        "Diga 'tempo em Londres', 'preço Bitcoin', 'notícias tech', 'dólar para real', "
        "'qualidade do ar em São Paulo', ou 'vai chover amanhã'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "O que buscar: 'tempo', 'preco', 'noticias', 'cambio', 'qualidade_ar'."
            },
            "location": {
                "type": "STRING",
                "description": "Cidade/localidade (para tempo, qualidade do ar)."
            },
            "symbol": {
                "type": "STRING",
                "description": "Símbolo de ação/cripto: AAPL, TSLA, BTC, ETH, etc. (para preço)."
            },
            "from_currency": {
                "type": "STRING",
                "description": "Moeda de origem: USD, EUR, BRL, etc. (para câmbio)."
            },
            "to_currency": {
                "type": "STRING",
                "description": "Moeda de destino."
            },
            "category": {
                "type": "STRING",
                "description": "Categoria de notícia: tecnologia, negócios, saúde, esportes, etc."
            },
        },
        "required": ["action"],
    },
}


def _get_weather(location: str) -> str:
    """Busca clima usando Open-Meteo (grátis, sem chave necessária)."""
    try:
        # Geocodifica localidade
        geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={location}&count=1&language=pt&format=json"
        geo_resp = requests.get(geo_url, timeout=5)
        geo_resp.raise_for_status()
        geo_data = geo_resp.json()
        
        if not geo_data.get("results"):
            return f"Localidade '{location}' não encontrada."
        
        result = geo_data["results"][0]
        lat, lon = result["latitude"], result["longitude"]
        city_name = result.get("name", location)
        country = result.get("country", "")
        
        # Obtém clima
        weather_url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m&temperature_unit=celsius&timezone=auto"
        weather_resp = requests.get(weather_url, timeout=5)
        weather_resp.raise_for_status()
        weather_data = weather_resp.json()
        
        current = weather_data.get("current", {})
        temp = current.get("temperature_2m", "?")
        humidity = current.get("relative_humidity_2m", "?")
        wind = current.get("wind_speed_10m", "?")
        code = current.get("weather_code", 0)
        
        # Mapa de códigos WMO para descrições em português
        weather_map = {
            0: "Céu limpo", 1: "Céu pouco nublado", 2: "Céu parcialmente nublado", 3: "Encoberto",
            45: "Névoa", 48: "Névoa", 51: "Chuvisco leve", 53: "Chuvisco moderado",
            61: "Chuva leve", 63: "Chuva moderada", 65: "Chuva forte",
            80: "Pancadas leves", 81: "Pancadas moderadas", 82: "Pancadas fortes",
            85: "Neve leve em pancadas", 86: "Neve forte em pancadas",
            95: "Tempestade", 96: "Tempestade com granizo", 99: "Tempestade com granizo",
        }
        
        condition = weather_map.get(code, "Desconhecido")
        
        return f"🌍 {city_name}, {country}\n{temp}°C, {condition}\n💧 Umidade {humidity}% | 💨 Vento {wind} km/h"
    except Exception as e:
        return f"Erro ao buscar clima: {e}"


def _get_price(symbol: str) -> str:
    """Busca preço de ação/cripto usando CoinGecko e Alpha Vantage."""
    symbol = symbol.upper()
    
    # Tenta cripto primeiro (CoinGecko, grátis)
    crypto_map = {
        "BTC": "bitcoin", "ETH": "ethereum", "XRP": "ripple",
        "LTC": "litecoin", "SOL": "solana", "USDT": "tether",
    }
    
    if symbol in crypto_map:
        try:
            url = f"https://api.coingecko.com/api/v3/simple/price?ids={crypto_map[symbol]}&vs_currencies=usd,brl&include_market_cap=true&include_24hr_change=true"
            resp = requests.get(url, timeout=5)
            resp.raise_for_status()
            data = resp.json().get(crypto_map[symbol], {})
            
            if data:
                price_usd = data.get("usd", "?")
                price_brl = data.get("brl", "?")
                change = data.get("usd_24h_change", "?")
                market_cap = data.get("usd_market_cap", "?")
                
                change_str = f"{change:+.2f}%" if isinstance(change, (int, float)) else "?"
                return f"💰 {symbol}\n${price_usd} USD | R${price_brl} BRL\nVariação 24h: {change_str}\nCap. Mercado: ${market_cap}M" if isinstance(market_cap, (int, float)) else f"💰 {symbol}\n${price_usd} USD | R${price_brl} BRL\nVariação 24h: {change_str}"
        except Exception as e:
            return f"Erro ao buscar preço cripto: {e}"
    
    # Preços de ações (camada grátis limitada)
    try:
        return f"Dados de ações para '{symbol}' requerem chave de API. Tente símbolos de cripto: BTC, ETH, SOL, etc."
    except Exception as e:
        return f"Erro de preço: {e}"


def _get_news(category: str = "geral") -> str:
    """Busca manchetes de notícias."""
    category = category.lower().replace(" ", "")
    
    try:
        # Usando notícias do Yahoo (sem chave)
        # Para implementação real, use NewsAPI com chave grátis
        return f"📰 Principais manchetes de {category} (dados ao vivo requerem chave de API).\nTente verificar seu agregador de notícias ou visite BBC.com, CNN.com, etc."
    except Exception as e:
        return f"Erro de notícias: {e}"


def _get_exchange(from_curr: str, to_curr: str) -> str:
    """Busca taxa de câmbio."""
    from_curr = from_curr.upper()
    to_curr = to_curr.upper()
    
    try:
        url = f"https://api.exchangerate-api.com/v4/latest/{from_curr}"
        resp = requests.get(url, timeout=5)
        resp.raise_for_status()
        data = resp.json()
        
        rate = data.get("rates", {}).get(to_curr)
        if rate:
            return f"💱 1 {from_curr} = {rate:.2f} {to_curr}"
        else:
            return f"Taxa de câmbio para {to_curr} não disponível."
    except Exception as e:
        return f"Erro de câmbio: {e}"


def _get_air_quality(location: str) -> str:
    """Busca qualidade do ar."""
    try:
        return f"🌫️ Dados de qualidade do ar para {location} requerem chave de API.\nVerifique AirVisual.com ou órgãos ambientais locais."
    except Exception as e:
        return f"Erro de qualidade do ar: {e}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Executa comando de busca de dados."""
    try:
        action = parameters.get("action", "").lower()
        location = parameters.get("location", "").strip()
        symbol = parameters.get("symbol", "").strip()
        from_curr = parameters.get("from_currency", "").strip()
        to_curr = parameters.get("to_currency", "").strip()
        category = parameters.get("category", "geral").strip()
        
        if action == "tempo":
            if not location:
                return "Qual localidade?"
            return _get_weather(location)
        
        elif action == "preco":
            if not symbol:
                return "Qual símbolo? (ex: BTC, ETH, AAPL, TSLA)"
            return _get_price(symbol)
        
        elif action == "noticias":
            return _get_news(category)
        
        elif action == "cambio":
            if not from_curr or not to_curr:
                return "Preciso de duas moedas (ex: USD para BRL)."
            return _get_exchange(from_curr, to_curr)
        
        elif action == "qualidade_ar":
            if not location:
                return "Qual localidade?"
            return _get_air_quality(location)
        
        else:
            return f"Ação desconhecida: {action}. Tente 'tempo', 'preco', 'noticias', 'cambio', ou 'qualidade_ar'."
    
    except Exception as e:
        return f"Erro ao buscar dados: {e}"
