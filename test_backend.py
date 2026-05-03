import sys
try:
    from backend.api.routes import router
    print("Routes loaded successfully")
except Exception as e:
    print(f"Error loading routes: {e}")
