import requests
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any

# Import configurations from the local config file
# This assumes your config.py is in the same directory
from .config import STRATEGIES, TENANTS

def run_notification_job(strategy_id: str, manual_date: Optional[str] = None) -> Dict[str, Any]:
    """
    The main execution engine.
    1. Loads the strategy & tenant credentials.
    2. Calculates the target date (or uses the manual override).
    3. Fetches bookings from Ventrata.
    4. Filters bookings based on the strategy criteria.
    5. Maps the booking data to generic variables (var1, var2, etc.).
    6. Sends the result to Trengo.
    """
    
    # --- STEP 1: LOAD CONFIGURATION ---
    # Find the strategy object by its ID
    strategy = next((s for s in STRATEGIES if s['id'] == strategy_id), None)
    if not strategy:
        print(f"Error: Strategy '{strategy_id}' not found.")
        return {"status": "error", "message": f"Strategy '{strategy_id}' not found"}
        
    # Look up the tenant (credentials) associated with this strategy
    tenant_id = strategy['tenant_id']
    tenant = TENANTS.get(tenant_id)
    if not tenant:
        print(f"Error: Tenant '{tenant_id}' not found for strategy '{strategy_id}'.")
        return {"status": "error", "message": f"Tenant '{tenant_id}' not found"}
    if not tenant.get('api_key'):
        print(f"Error: Missing Ventrata API key for tenant '{tenant_id}'.")
        return {"status": "error", "message": f"Missing Ventrata API key for tenant '{tenant_id}'"}
    if not tenant.get('trengo_token'):
        print(f"Error: Missing Trengo token for tenant '{tenant_id}'.")
        return {"status": "error", "message": f"Missing Trengo token for tenant '{tenant_id}'"}

    # --- STEP 2: DETERMINE TARGET DATE ---
    if manual_date:
        # If the user provided a specific date via the UI/API, use it.
        target_date_str = manual_date
        print(f"Starting Manual Run: Strategy='{strategy['name']}' | Date={target_date_str}")
    else:
        # Otherwise, calculate the date using the 'days_offset' from config.
        # Default is 1 (Tomorrow) if not specified.
        offset = strategy.get('days_offset', 1)
        target_date = datetime.now() + timedelta(days=offset)
        target_date_str = target_date.strftime('%Y-%m-%d')
        print(f"Starting Cron Run: Strategy='{strategy['name']}' | Date={target_date_str} (Offset {offset})")

    # --- STEP 3: FETCH DATA FROM VENTRATA ---
    # We use the tenant-specific API key here.
    api_key = tenant['api_key']
    ventrata_url = 'https://api.ventrata.com/octo/bookings'
    headers = {
        'Authorization': f"Bearer {api_key}",
        'Octo-Capabilities': 'octo/pricing'  # Required header for some Octo endpoints
    }
    
    try:
        response = requests.get(
            ventrata_url, 
            headers=headers, 
            params={'localDate': target_date_str},
            timeout=10
        )
        response.raise_for_status()
        bookings = response.json()
    except requests.exceptions.RequestException as e:
        print(f"Ventrata API Error: {e}")
        return {"status": "error", "message": f"Ventrata API failed: {str(e)}"}

    print(f"Fetched {len(bookings)} bookings from Ventrata.")

    # --- STEP 4 & 5: FILTER AND TRANSFORM ---
    results = []
    
    for booking in bookings:
        # 4a. Qualification (Filtering)
        # We check if this specific booking matches the strategy's criteria
        filters = strategy['filters']
        
        # Check Product Name
        if booking.get('product', {}).get('internalName') != filters.get('product_name'):
            continue
            
        # Check Status (e.g., CONFIRMED)
        if booking.get('status') != filters.get('status'):
            continue

        # (Optional) Add more filters here easily in the future
        # if filters.get('min_tickets') and ... 
        
        # 4b. Transformation (Mapping)
        # We dynamically find the mapper function string name in the config 
        # and execute the corresponding function defined below.
        mapper_func_name = strategy['mapper']
        if mapper_func_name in globals():
            mapper_func = globals()[mapper_func_name]
            try:
                # Run the mapper to get clean data (phone, name, var1, var2...)
                mapped_data = mapper_func(booking)
            except Exception as e:
                print(f"Mapping Error on booking {booking.get('id')}: {e}")
                continue
        else:
            print(f"Error: Mapper function '{mapper_func_name}' is not defined.")
            continue

        # --- STEP 6: SEND TO TRENGO ---
        # Only send if we successfully mapped the data
        if mapped_data:
            # We pass the tenant's specific Trengo token and the strategy's specific Flow ID
            send_success = send_trengo_message(
                data=mapped_data, 
                token=tenant['trengo_token'], 
                flow_id=strategy['trengo_flow']
            )
            
            results.append({
                "booking_id": booking.get('id'),
                "recipient": mapped_data['phone'],
                "sent": send_success,
                "data": mapped_data
            })

    # Summary Report
    success_count = len([r for r in results if r['sent']])
    print(f"Job Complete. Processed: {len(results)} | Sent: {success_count}")
    
    return {
        "status": "success",
        "target_date": target_date_str,
        "total_found": len(bookings),
        "total_processed": len(results),
        "details": results
    }

def send_trengo_message(data: Dict, token: str, flow_id: str) -> bool:
    """
    Sends the mapped data to the Trengo Workflows 'Capture' endpoint.
    Ref: https://api.workflows.trengo.com/capture/{workflow_id}
    """
    # CORRECTED: The flow_id is part of the URL, not the body
    url = f"https://api.workflows.trengo.com/capture/{flow_id}"
    
    # 1. Base Payload (No flow_id here)
    payload = {
        "contact": {
            "identifier": {
                "type": "PHONE",
                "value": data['phone']
            }
        },
        "variables": [
            # Standard variables we always want
            {"key": "phone_name", "value": data['name']}
        ]
    }
    
    # 2. Dynamic Variable Injection
    # Loops through 'var1', 'var2', etc. in the mapped data
    for key, value in data.items():
        if key.startswith("var"):
            payload["variables"].append({
                "key": key,
                "value": str(value) 
            })

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        response.raise_for_status()
        print(f" -> Sent to Trengo URL: {url}")
        return True
        
    except requests.exceptions.RequestException as e:
        resp_text = e.response.text if getattr(e, "response", None) is not None else ""
        print(f"Trengo Send Failed for {data['phone']}: {e}")
        if resp_text:
            print(f"Response body: {resp_text}")
        return False


# --- MAPPERS ---
# These functions transform the messy API data into clean 'var1', 'var2' formats.
# They are referenced by string name in 'config.py'.

def map_xmas_cruise(booking: Dict) -> Dict:
    """
    Logic for: Cruise with Father Christmas
    var1: Boat Name
    var2: Flag Color
    """
    # Extract option reference safely
    option_ref = booking.get('option', {}).get('reference')
    
    # The core logic
    is_katherine = (option_ref == 'XMASKAT')
    
    return {
        "phone": booking['contact']['phoneNumber'],
        "name": booking['contact']['firstName'],
        
        # Map variables based on the boat logic
        "var1": "Katherine" if is_katherine else "Isabel",
        "var2": "🔴 Red Flag" if is_katherine else "🟢 Green Flag"
    }

def map_review_request(booking: Dict) -> Dict:
    """
    Logic for: Post-Trip Review
    var1: Trip Name
    """
    return {
        "phone": booking['contact']['phoneNumber'],
        "name": booking['contact']['firstName'],
        
        "var1": "Manchester Sightseeing Cruise" # Static value for this campaign
    }
