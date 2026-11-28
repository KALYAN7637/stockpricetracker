"""Set or reset user passwords from a terminal.

    python manage_users.py            # prompts for every user's password
    python manage_users.py kasi       # set one user's password
    python manage_users.py --list     # show which users have a password
"""
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from tracker import auth  # noqa: E402
from tracker.config import USERS  # noqa: E402


def set_one(username):
    while True:
        pw = getpass.getpass(f"New password for {USERS[username]['name']}: ")
        if pw != getpass.getpass("Repeat: "):
            print("  Passwords don't match, try again.")
            continue
        try:
            auth.set_password(username, pw)
            print(f"  ✔ Password set for {username}")
            return
        except ValueError as e:
            print(f"  {e}")


def main(args):
    if args and args[0] == "--list":
        have = set(auth.configured_users())
        for u, p in USERS.items():
            print(f"{u:10} {p['role']:6} {'password set' if u in have else 'NO PASSWORD'}")
        return
    targets = args or list(USERS)
    for u in targets:
        if u not in USERS:
            sys.exit(f"Unknown user '{u}'. Known users: {', '.join(USERS)}")
        set_one(u)


if __name__ == "__main__":
    main(sys.argv[1:])
