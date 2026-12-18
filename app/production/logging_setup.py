"""Structured application logging (text or JSON, env-selectable).

Configures a single root "stubase" logger plus the Flask/Werkzeug loggers so
every log line carries ``request_id`` and the standard fields (level,
logger name, module, timestamp). ``LOG_FORMAT=json`` emits one JSON object
per line (for log aggregators); ``LOG_FORMAT=text`` emits human-readable
lines.
"""
import json
import logging
import sys
from datetime import UTC, datetime


class _JsonFormatter(logging.Formatter):
    def format(self, record):
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Merge structured extras (method, path, status, duration_ms,
        # request_id, remote) into the JSON object.
        for key in (
            "method", "path", "status", "duration_ms",
            "request_id", "remote",
        ):
            if key in record.__dict__:
                entry[key] = record.__dict__[key]
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


def _request_id_in(record):
    request_id = record.__dict__.get("request_id", "")
    return f" req={request_id}" if request_id else ""


class _TextFormatter(logging.Formatter):
    def format(self, record):
        base = (
            f"{datetime.fromtimestamp(record.created, UTC).isoformat()} "
            f"{record.levelname:<8} {record.name}"
            f"{_request_id_in(record)} :: {record.getMessage()}"
        )
        if record.exc_info:
            base = f"{base}\n{self.formatException(record.exc_info)}"
        return base


def configure_logging(app):
    level_name = app.config.get("LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    log_format = app.config.get("LOG_FORMAT", "text")

    formatter = (
        _JsonFormatter()
        if log_format == "json"
        else _TextFormatter()
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_names = ("stubase", "app", "flask", "werkzeug")
    for name in root_names:
        lg = logging.getLogger(name)
        lg.setLevel(level)
        lg.propagate = False
        if not any(isinstance(h, logging.StreamHandler) for h in lg.handlers):
            lg.addHandler(handler)
        else:
            for h in lg.handlers:
                if isinstance(h, logging.StreamHandler):
                    h.setFormatter(formatter)
    # The "stubase.request" logger inherits from "stubase".
    app.logger.setLevel(level)
    for h in app.logger.handlers:
        h.setFormatter(formatter)
    app.logger.propagate = False
