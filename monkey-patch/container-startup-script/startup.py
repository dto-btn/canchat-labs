import base64
import os
import secrets
import sys
from pathlib import Path

# Secret key management

if not os.getenv("WEBUI_SECRET_KEY") and not os.getenv("WEBUI_JWT_SECRET_KEY"):
    key_file = Path(
        os.getenv("WEBUI_SECRET_KEY_FILE", ".webui_secret_key")
    )

    if not key_file.exists():
        key_length = int(os.getenv("WEBUI_SECRET_KEY_LENGTH", "24"))

        if key_length <= 0:
            raise ValueError("Secret key length must be positive")

        key_file.parent.mkdir(parents=True, exist_ok=True)

        key = base64.b64encode(
            secrets.token_bytes(key_length)
        ).decode()

        with os.fdopen(
            os.open(key_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
            "w",
        ) as file:
            file.write(key)

    os.environ["WEBUI_SECRET_KEY"] = key_file.read_text().strip()

# Launch Uvicorn

args = [
    sys.executable,
    "-m",
    "uvicorn",
    "open_webui.main:app",
    "--host",
    os.getenv("HOST", "0.0.0.0"),
    "--port",
    os.getenv("PORT", "8080"),
    "--forwarded-allow-ips",
    os.getenv("FORWARDED_ALLOW_IPS", "*"),
]

args.extend(
    sys.argv[1:] or [
        "--workers",
        os.getenv("UVICORN_WORKERS", "1"),
        "--ws-per-message-deflate",
        os.getenv("UVICORN_WS_PER_MESSAGE_DEFLATE", "true"),
    ]
)

os.execv(sys.executable, args)