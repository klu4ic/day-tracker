"""Admin commands.

    python -m app.cli create-user evkei
    python -m app.cli set-password evkei
"""

import argparse
import getpass
import sys

from .db import SessionLocal
from .services import ServiceError, create_user, set_password


def _ask_password() -> str:
    first = getpass.getpass("Пароль: ")
    second = getpass.getpass("Ще раз: ")
    if first != second:
        sys.exit("Паролі не збігаються")
    return first


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("create-user", help="створити користувача зі стандартними задачами").add_argument("username")
    sub.add_parser("set-password", help="змінити пароль").add_argument("username")
    args = parser.parse_args(argv)

    password = _ask_password()
    with SessionLocal() as db:
        try:
            if args.command == "create-user":
                user = create_user(db, args.username, password)
                print(f"Готово: користувач {user.username} створений")
            else:
                set_password(db, args.username, password)
                print("Пароль змінено")
        except ServiceError as exc:
            sys.exit(str(exc))


if __name__ == "__main__":
    main()
