"""Receive only this dictation session's submitted prompt and stop the turn."""
import json
import socket
import sys


def main():
    reason = "Dictation captured"
    try:
        prompt = json.load(sys.stdin)["prompt"]
        if not isinstance(prompt, str):
            raise ValueError("Invalid prompt")
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as channel:
            channel.settimeout(1)
            channel.sendto(prompt.encode("utf-8"), sys.argv[1])
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        reason = "Dictation receiver unavailable"
    # Even a delivery error must stop the prompt before the conversation turn.
    print(json.dumps({"continue": False, "stopReason": reason}))


if __name__ == "__main__":
    main()
