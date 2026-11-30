from sqlalchemy import text

from backend.app.db.session import engine


def check_database_connection():
    with engine.connect() as connection:
        result = connection.execute(text("SELECT version()"))

        print("\nDATABASE CONNECTED SUCCESSFULLY!")
        print("PostgreSQL version:")
        print(result.scalar())


if __name__ == "__main__":
    check_database_connection()