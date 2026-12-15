
from pathlib import Path
import sys
import getpass

import bcrypt
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env")

from app.db_manager import DatabaseConnection


def create_user():

    print("\n--- Create Employee Analytics User ---")

    username = input("Enter username: ").strip()

    if not username or len(username) > 50:
        print("Username must contain 1-50 characters.")
        return

    password = getpass.getpass("Enter password: ")
    confirm_password = getpass.getpass("Confirm password: ")

    if len(password) < 5:
        print("Password must contain at least 5 characters.")
        return

    if len(password.encode("utf-8")) > 72:
        print("Password must not exceed 72 bytes.")
        return

    if password != confirm_password:
        print("Passwords do not match.")
        return

    role = input("Enter role (admin/user): ").strip().lower()

    if role not in ["admin", "user"]:
        print("Invalid role. Choose admin or user.")
        return

    # Generate bcrypt password hash
    password_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    try:
        db = DatabaseConnection()

        with db.connection(commit=True) as conn:
            cursor = conn.cursor()

            cursor.execute(
                """
                INSERT INTO users
                (username, password_hash, role)
                VALUES (%s, %s, %s)
                """,
                (username, password_hash, role)
            )

            cursor.close()

        print(f"\nUser '{username}' created successfully!")

    except Exception as e:
        print(f"\nCould not create user: {e}")


if __name__ == "__main__":
    create_user()
