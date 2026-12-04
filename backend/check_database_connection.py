"""Check the MySQL connection before trying to start the web app."""
import sys
import mysql.connector
from backend.database_connection import connect_db


def main():
    try:
        conn = connect_db()
        try:
            cur = conn.cursor()
            cur.execute("SELECT DATABASE()")
            name = cur.fetchone()[0]
            cur.execute("SHOW TABLES")
            table_count = len(cur.fetchall())
            cur.execute("SELECT COUNT(*) FROM factories")
            factory_count = cur.fetchone()[0]
            print("SUCCESS: Python connected to MySQL.")
            print(f"Database: {name}")
            print(f"Visible tables: {table_count}")
            print(f"Factories: {factory_count}")
            if table_count < 26:
                print('ERROR: Expected 26 tables. Run the full 01_schema_v1.sql script.')
                sys.exit(1)
            if factory_count == 0:
                print("Tip: Run database/sql/02_demo_setup.sql in MySQL Workbench.")
            cur.close()
        finally:
            conn.close()
    except mysql.connector.Error as exc:
        print("MySQL connection failed.")
        print("Check the MySQL service, database setup, and credentials in .env.")
        print(f"MySQL error code: {exc.errno}")
        sys.exit(1)


if __name__ == "__main__":
    main()
