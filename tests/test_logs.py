import json
import logging
import sys

from payment_gateway_api.logs import JsonFormatter


def make_record(**extra: object) -> logging.LogRecord:
    record = logging.makeLogRecord({"name": "test", "levelname": "INFO", "msg": "hello %s"})
    record.args = ("world",)
    record.__dict__.update(extra)
    return record


def test_json_formatter_puts_extra_fields_at_the_top_level() -> None:
    line = JsonFormatter().format(make_record(payment_id="abc", status="Authorized"))

    entry = json.loads(line)
    assert entry["level"] == "INFO"
    assert entry["logger"] == "test"
    assert entry["message"] == "hello world"
    assert (entry["payment_id"], entry["status"]) == ("abc", "Authorized")
    assert "time" in entry
    assert "args" not in entry  # standard attributes are left out


def test_json_formatter_includes_the_exception() -> None:
    try:
        raise ValueError("boom")
    except ValueError:
        record = make_record()
        record.exc_info = sys.exc_info()

    entry = json.loads(JsonFormatter().format(record))

    assert "ValueError: boom" in entry["exception"]
