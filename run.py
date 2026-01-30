import os
from pathlib import Path
from dotenv import load_dotenv
from app import create_app

# Load environment variables from .env file
env_path = Path(__file__).parent / '.env'
if env_path.exists():
    load_dotenv(env_path)
    print(f"Loaded .env from {env_path}")

app = create_app()

if __name__ == "__main__":
    # Only enable debug mode in development
    debug = os.getenv("FLASK_ENV", "production") == "development"
    # Uncomment the line below to force debug mode
    # debug = True
    app.run(host="0.0.0.0", port=5000, debug=debug)
