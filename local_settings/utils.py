import os
from motor.motor_asyncio import AsyncIOMotorClient
import phonenumbers
import pycountry


MONGO_URI =  os.getenv(
    "MONGO_URI",
    "mongodb+srv://testuser:QhUWwueGVgL5xtNy@cluster0.wlpvoho.mongodb.net/"
)
DB_NAME = "test_db"

client = AsyncIOMotorClient(MONGO_URI)
db = client[DB_NAME]



def generate_country_codes_with_currency():
    """
    Generate a sorted list of countries with their phone code and currency.
    Returns: [{ "name": "India", "code": "+91", "currency": "INR" }, ...]
    """
    result = []
    seen = set()

    for country in pycountry.countries:
        try:

            code = phonenumbers.country_code_for_region(country.alpha_2)

            currency = None
            try:
                currency = pycountry.currencies.get(numeric=country.numeric).alpha_3
            except Exception:
                currency = None

            if code and (country.alpha_2, code) not in seen:
                result.append({
                    "name": country.name,
                    "code": f"+{code}",
                    "currency": currency or "N/A"
                })
                seen.add((country.alpha_2, code))
        except Exception:
            continue


    return sorted(result, key=lambda x: x["name"])



def get_local_settings_collection():
    """Return the global 'local_settings' MongoDB collection."""
    return db["local_settings"]
