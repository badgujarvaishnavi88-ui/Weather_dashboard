from datetime import datetime

import requests
from flask import Flask, render_template, request

app = Flask(__name__)

# The two services we will call
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"   # city name -> latitude/longitude
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"          # latitude/longitude -> weather

# The API sends a number (weather_code). This translates it to words + emoji.
WEATHER_CODES = {
    0: ("Clear sky", "☀️"),
    1: ("Mostly clear", "🌤️"),
    2: ("Partly cloudy", "⛅"),
    3: ("Overcast", "☁️"),
    45: ("Fog", "🌫️"),
    48: ("Fog", "🌫️"),
    51: ("Light drizzle", "🌦️"),
    53: ("Drizzle", "🌦️"),
    55: ("Heavy drizzle", "🌧️"),
    61: ("Light rain", "🌧️"),
    63: ("Rain", "🌧️"),
    65: ("Heavy rain", "🌧️"),
    71: ("Light snow", "🌨️"),
    73: ("Snow", "❄️"),
    75: ("Heavy snow", "❄️"),
    80: ("Rain showers", "🌦️"),
    81: ("Rain showers", "🌧️"),
    82: ("Violent showers", "⛈️"),
    95: ("Thunderstorm", "⛈️"),
    96: ("Thunderstorm with hail", "⛈️"),
    99: ("Thunderstorm with hail", "⛈️"),
}


def describe(code):
    """Turn a weather code (number) into (text, emoji)."""
    return WEATHER_CODES.get(code, ("Unknown", "❓"))


def find_city(name):
    """Ask the geocoding API where the city is. Returns a dict, or None if not found."""
    response = requests.get(
        GEOCODE_URL,
        params={"name": name, "count": 1},
        timeout=10,
    )
    response.raise_for_status()
    data = response.json()

    results = data.get("results")
    if not results:
        return None

    place = results[0]
    return {
        "name": place["name"],
        "country": place.get("country", ""),
        "lat": place["latitude"],
        "lon": place["longitude"],
    }


def get_weather(lat, lon):
    """Get current weather + 5 day forecast and return a clean dictionary."""
    response = requests.get(
        FORECAST_URL,
        params={
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min",
            "timezone": "auto",
            "forecast_days": 5,
        },
        timeout=10,
    )
    response.raise_for_status()
    data = response.json()

    current = data["current"]
    text, icon = describe(current["weather_code"])

    daily = data["daily"]
    forecast = []
    for i in range(len(daily["time"])):
        day_text, day_icon = describe(daily["weather_code"][i])
        day_name = datetime.strptime(daily["time"][i], "%Y-%m-%d").strftime("%a, %d %b")
        forecast.append({
            "day": day_name,
            "icon": day_icon,
            "text": day_text,
            "max": round(daily["temperature_2m_max"][i]),
            "min": round(daily["temperature_2m_min"][i]),
        })

    return {
        "temp": round(current["temperature_2m"]),
        "feels_like": round(current["apparent_temperature"]),
        "humidity": current["relative_humidity_2m"],
        "wind": current["wind_speed_10m"],
        "text": text,
        "icon": icon,
        "forecast": forecast,
    }


@app.route("/", methods=["GET", "POST"])
def home():
    weather = None
    error = None

    if request.method == "POST":
        city_name = request.form.get("city", "").strip()

        if not city_name:
            error = "Please type a city name."
        else:
            try:
                place = find_city(city_name)
                if place is None:
                    error = f"Sorry, I could not find '{city_name}'. Check the spelling."
                else:
                    weather = get_weather(place["lat"], place["lon"])
                    weather["place"] = place
            except requests.exceptions.RequestException:
                error = "Could not reach the weather service. Please try again."

    return render_template("index.html", weather=weather, error=error)


if __name__ == "__main__":
    app.run(debug=True)