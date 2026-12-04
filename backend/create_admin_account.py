"""Run once: python create_admin.py. No hard-coded passwords."""
from getpass import getpass
from werkzeug.security import generate_password_hash
from mysql.connector import IntegrityError
from backend.database_connection import database


def main():
    username = input("Choose admin username: ").strip()
    password = getpass("Choose admin password (12+ characters): ")
    if not username or len(username) > 80 or len(password) < 12:
        print("Username is required and password must contain at least 12 characters.")
        return
    try:
        with database() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO users (username, password_hash, user_role) VALUES (%s, %s, 'ADMIN')",
                (username, generate_password_hash(password)),
            )
            cur.close()
        print("Admin account created. Start the app using: python app.py")
    except IntegrityError:
        print("That username already exists. Choose another username.")


if __name__ == "__main__":
    main()
