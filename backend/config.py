import os
from pathlib import Path

from dotenv import load_dotenv

# Load environment variables from a local .env file if present (explicit path avoids stdin stack issues)
load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")

# Load env vars safely
TENANTS = {
    "mrt": {
        "name": "Manchester River Tours",
        "api_key": os.getenv("VENTRATA_KEY_MRT"),
        "trengo_token": os.getenv("TRENGO_TOKEN_MRT")
    }
}

STRATEGIES = [
    {
        "id": "xmas_eve",
        "name": "Father Christmas - Day Before",
        "tenant_id": "mrt", 
        "trengo_flow": "ZCn3IaEKKOugp36erucP1voAlX3US8Pa",
        
        # NEW: Define when this should run relative to "Today"
        # 1 = Tomorrow, 0 = Today, -1 = Yesterday, 7 = Next Week
        "days_offset": 1, 
        
        "filters": {
            "product_name": "Cruise with Father Christmas",
            "status": "CONFIRMED"
        },
        "mapper": "map_xmas_cruise" 
    },
    {
        "id": "post_trip_review",
        "name": "Post-Trip Review Request",
        "tenant_id": "mrt",
        
        # Run this 1 day AFTER the trip (Past)
        "days_offset": -1, 
        
        "filters": { "product_name": "Manchester Sightseeing", "status": "REDEEMED" },
        "mapper": "map_review_request"
    }
]
