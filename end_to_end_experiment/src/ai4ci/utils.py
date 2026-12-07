import json
import time
import uuid


def new_id() -> str:
    return str(uuid.uuid4())


def timestamp() -> dict:
    return {"seconds": int(time.time()), "nanoseconds": 0}


def save_json(path: str, data) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def countdown(seconds: float, message: str) -> None:
    """Wait `seconds`, showing `message` on one line with `{left}` replaced by the time left (MM:SS)."""
    end = time.monotonic() + seconds
    while (left := end - time.monotonic()) > 0:
        minutes, secs = divmod(int(left + 0.999), 60)
        print("\r" + message.format(left=f"{minutes:02d}:{secs:02d}"), end="", flush=True)
        time.sleep(min(1, left))
    print("\r" + message.format(left="00:00"))
