import os
from pathlib import Path
from dotenv import load_dotenv
from app import create_app  # noqa: E402

# Load environment variables from .env file
env_path = Path(__file__).parent / '.env'
if env_path.exists():
    load_dotenv(env_path)
    print(f"Loaded .env from {env_path}")

app = create_app()

if __name__ == "__main__":
    # Only enable debug mode in development.
    # NEVER force debug=True here — it exposes stack traces and interactive debugger.
    debug = os.getenv("FLASK_ENV", "production") == "development"
    app.run(host="0.0.0.0", port=5000, debug=debug)
