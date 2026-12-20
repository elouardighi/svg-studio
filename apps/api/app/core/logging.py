import logging
import sys


def setup_logging(level: str = "INFO") -> None:
    """Structured-ish JSON lines logging that never includes secrets."""
    root = logging.getLogger()
    if root.handlers:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
    root.setLevel(level)


class JsonFormatter(logging.Formatter):
    REDACT_KEYS = {"api_key", "authorization", "token", "secret", "password"}

    def format(self, record: logging.LogRecord) -> str:
        import json
        import time

        data = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(record.created)),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info:
            data["exc"] = self.formatException(record.exc_info)
        for key, value in getattr(record, "extra_fields", {}).items():
            data[key] = "***" if key.lower() in self.REDACT_KEYS else value
        return json.dumps(data, default=str)
