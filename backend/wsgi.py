import os
from app import create_app

env_name = os.environ.get("FLASK_ENV", "production").lower()
if env_name not in {"development", "testing", "production"}:
    env_name = "production"

app = create_app(env_name)

if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "5000"))
    app.run(host=host, port=port, debug=False)
