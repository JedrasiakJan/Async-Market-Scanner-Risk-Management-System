import httpx
from src.core.config import settings
from datetime import datetime

async def wyslij_alert_discord(symbol: str, typ_alertu: str, aktualna_cena: float, wartosc_wskaznika: float, wiadomosc: str) -> bool:
    """
    Wysyła asynchronicznie sformatowany alert (Rich Embed) na Discorda przez Webhook.
    """
    url_webhooka = settings.DISCORD_WEBHOOK_URL
    
    # Zabezpieczenie na wypadek, gdyby url nie był skonfigurowany lub był domyślny
    if not url_webhooka or "twój_kod_tutaj" in url_webhooka:
        print(f"[Notifier] Brak skonfigurowanego Webhooka. Pomijam wysyłkę dla {symbol}.")
        return False

    # Dobieramy kolor paska bocznego w zależności od typu alertu (szesnastkowo na system dziesiętny)
    # Czerwony dla spadków (Drawdown), fioletowy/niebieski dla RSI i wolumenu
    kolor = 15158332 if typ_alertu == "DRAWDOWN" else 3447003

    # Tworzymy strukturę JSON akceptowaną przez Discord API
    payload = {
        "username": "Financial Bot",
        "avatar_url": "https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?auto=format&fit=crop&w=120&h=120&q=80",
        "embeds": [
            {
                "title": f"🚨 ALERT RYNKOWY: {symbol} ({typ_alertu})",
                "description": wiadomosc,
                "color": kolor,
                "fields": [
                    {
                        "name": "Aktualna Cena",
                        "value": f"**{aktualna_cena:.2f} USD**",
                        "inline": True
                    },
                    {
                        "name": "Wartość Wskaźnika",
                        "value": f"`{wartosc_wskaznika}`",
                        "inline": True
                    }
                ],
                "footer": {
                    "text": "System Monitorowania Giełdy"
                },
                "timestamp": datetime.utcnow().isoformat()
            }
        ]
    }

    try:
        # Wysyłamy asynchroniczne zapytanie POST do Discorda
        async with httpx.AsyncClient() as client:
            response = await client.post(url_webhooka, json=payload)
            
            if response.status_code in [200, 204]:
                print(f"[Notifier] Alert {typ_alertu} dla {symbol} wysłany pomyślnie.")
                return True
            else:
                print(f"[Notifier] Błąd Discord API ({response.status_code}): {response.text}")
                return False
                
    except Exception as e:
        print(f"[Notifier] Krytyczny błąd sieci podczas wysyłania alertu: {e}")
        return False

# === SEKRETY TESTOWYCH URUCHOMIEŃ ===
if __name__ == "__main__":
    import asyncio
    
    async def test():
        print("=== TEST SYSTEMU POWIADOMIEŃ DISCORD ===")
        # Symulujemy wysłanie przykładowego alertu
        await wyslij_alert_discord(
            symbol="AAPL",
            typ_alertu="DRAWDOWN",
            aktualna_cena=307.34,
            wartosc_wskaznika=10.78,
            wiadomosc="Cena Apple spadła o ponad 10% od lokalnego szczytu! Potencjalna okazja do zakupów."
        )
        
    asyncio.run(test())