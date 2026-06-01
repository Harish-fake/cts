import requests
from geopy.geocoders import Nominatim

def find_coffee_shops(city="Tiruchirappalli", limit=5):
    geolocator = Nominatim(user_agent="private_ai_assistant")
    location = geolocator.geocode(city)

    if not location:
        return "❌ Could not find your location."

    lat, lon = location.latitude, location.longitude

    query = f"""
    [out:json];
    node
      ["amenity"="cafe"]
      (around:2000,{lat},{lon});
    out;
    """

    url = "https://overpass-api.de/api/interpreter"
    response = requests.post(url, data=query)

    if response.status_code != 200:
        return "❌ Unable to fetch coffee shops."

    data = response.json()

    cafes = data.get("elements", [])

    if not cafes:
        return "❌ No coffee shops found nearby."

    result = "☕ Nearby Budget Coffee Shops:\n"
    for cafe in cafes[:limit]:
        name = cafe.get("tags", {}).get("name", "Unnamed Cafe")
        result += f"- {name}\n"

    return result
