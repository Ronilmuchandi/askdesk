import hashlib
import hmac
import os
from getpass import getpass
from dotenv import load_dotenv
import psycopg

load_dotenv()
USERS = {"ravi": "intern", "meera": "manager", "priya": "hr", "arun": "ceo"}


def scramble(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)


# check name and password, return role
def login(name, password):
    with psycopg.connect(os.environ["DB_URL"]) as db:
        row = db.execute("SELECT role, salt, hash FROM users WHERE name = %s", (name,)).fetchone()
    if row and hmac.compare_digest(scramble(password, row[1]), row[2]):
        return row[0]
    return None


# create the demo users
if __name__ == "__main__":
    with psycopg.connect(os.environ["DB_URL"]) as db:
        db.execute("CREATE TABLE IF NOT EXISTS users (name text PRIMARY KEY, role text, salt bytea, hash bytea)")
        for name, role in USERS.items():
            salt = os.urandom(16)
            password = getpass(f"New password for {name} ({role}): ")
            db.execute(
                "INSERT INTO users VALUES (%s, %s, %s, %s) ON CONFLICT (name) "
                "DO UPDATE SET role = EXCLUDED.role, salt = EXCLUDED.salt, hash = EXCLUDED.hash",
                (name, role, salt, scramble(password, salt)))
    print("Users saved.")
