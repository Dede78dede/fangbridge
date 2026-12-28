"""Demo Weather Plugin (mock)."""
def weather(city: str = "Rome") -> str:
    return f"Weather in {city}: Sunny, 22°C"

def forecast(city: str = "Rome") -> str:
    return f"3-day forecast for {city}: Sun, Clouds, Rain"
