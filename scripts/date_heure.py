"""Local clock only. No scheduled execution."""

from cortextools import get_datetime

if __name__ == "__main__":
    print(get_datetime().isoformat(timespec="seconds"))
