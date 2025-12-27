"""
Weather Service - Fetches weather data from Open-Meteo API
Free API, no key required
"""

import requests
from dataclasses import dataclass, field
from typing import Optional, List
from datetime import datetime
import time

# Weather code to description and icon mapping
WEATHER_CODES = {
    0: ("Clear sky", "sunny"),
    1: ("Mainly clear", "sunny"),
    2: ("Partly cloudy", "partly_cloudy"),
    3: ("Overcast", "cloudy"),
    45: ("Foggy", "foggy"),
    48: ("Fog", "foggy"),
    51: ("Light drizzle", "drizzle"),
    53: ("Drizzle", "drizzle"),
    55: ("Dense drizzle", "drizzle"),
    61: ("Slight rain", "rainy"),
    63: ("Rain", "rainy"),
    65: ("Heavy rain", "rainy"),
    66: ("Freezing rain", "rainy"),
    67: ("Heavy freezing rain", "rainy"),
    71: ("Slight snow", "snowy"),
    73: ("Snow", "snowy"),
    75: ("Heavy snow", "snowy"),
    77: ("Snow grains", "snowy"),
    80: ("Slight showers", "rainy"),
    81: ("Showers", "rainy"),
    82: ("Violent showers", "rainy"),
    85: ("Slight snow showers", "snowy"),
    86: ("Heavy snow showers", "snowy"),
    95: ("Thunderstorm", "stormy"),
    96: ("Thunderstorm with hail", "stormy"),
    99: ("Thunderstorm with heavy hail", "stormy"),
}

@dataclass
class ForecastDay:
    """Single day forecast data."""
    date: str  # e.g., "Mon", "Tue"
    high: float
    low: float
    weather_code: int
    description: str
    icon: str

@dataclass
class WeatherData:
    temperature: float
    feels_like: float
    humidity: int
    weather_code: int
    description: str
    icon: str
    high: float
    low: float
    wind_speed: float
    location: str
    timestamp: float
    forecast: List[ForecastDay] = field(default_factory=list)

def fetch_weather(latitude: float, longitude: float, location_name: str = "Unknown", 
                  temp_unit: str = "fahrenheit") -> Optional[WeatherData]:
    """
    Fetch current weather and 5-day forecast from Open-Meteo API.
    
    Args:
        latitude: Location latitude
        longitude: Location longitude  
        location_name: Display name for location
        temp_unit: "fahrenheit" or "celsius"
    
    Returns:
        WeatherData object or None on error
    """
    try:
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
            "daily": "temperature_2m_max,temperature_2m_min,weather_code",
            "temperature_unit": temp_unit,
            "wind_speed_unit": "mph",
            "timezone": "auto",
            "forecast_days": 5
        }
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        current = data["current"]
        daily = data["daily"]
        
        weather_code = current["weather_code"]
        description, icon = WEATHER_CODES.get(weather_code, ("Unknown", "unknown"))
        
        # Build 5-day forecast
        forecast = []
        for i in range(min(5, len(daily["time"]))):
            date_str = daily["time"][i]
            dt = datetime.strptime(date_str, "%Y-%m-%d")
            day_name = dt.strftime("%a")  # Mon, Tue, etc.
            
            day_code = daily["weather_code"][i]
            day_desc, day_icon = WEATHER_CODES.get(day_code, ("Unknown", "unknown"))
            
            forecast.append(ForecastDay(
                date=day_name,
                high=round(daily["temperature_2m_max"][i]),
                low=round(daily["temperature_2m_min"][i]),
                weather_code=day_code,
                description=day_desc,
                icon=day_icon
            ))
        
        return WeatherData(
            temperature=round(current["temperature_2m"]),
            feels_like=round(current["apparent_temperature"]),
            humidity=current["relative_humidity_2m"],
            weather_code=weather_code,
            description=description,
            icon=icon,
            high=round(daily["temperature_2m_max"][0]),
            low=round(daily["temperature_2m_min"][0]),
            wind_speed=round(current["wind_speed_10m"]),
            location=location_name,
            timestamp=time.time(),
            forecast=forecast
        )
        
    except Exception as e:
        print(f"Weather fetch error: {e}")
        return None


if __name__ == "__main__":
    # Test with New York coordinates
    weather = fetch_weather(40.7128, -74.0060, "New York")
    if weather:
        print(f"Location: {weather.location}")
        print(f"Temperature: {weather.temperature}°F")
        print(f"Feels like: {weather.feels_like}°F")
        print(f"Conditions: {weather.description}")
        print(f"High/Low: {weather.high}°F / {weather.low}°F")
        print(f"Humidity: {weather.humidity}%")
        print(f"Wind: {weather.wind_speed} mph")
        print(f"\n5-Day Forecast:")
        for day in weather.forecast:
            print(f"  {day.date}: {day.high}°/{day.low}° - {day.description}")
    else:
        print("Failed to fetch weather")
