
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from src.config import (
    DATABASE_HOST,
    DATABASE_PORT,
    DATABASE_NAME,
    DATABASE_USER,
    DATABASE_PASSWORD,
    DATABASE_CONNECT_TIMEOUT,
    QUERY_TIMEOUT_SECONDS,
    DB_POOL_SIZE,
    DB_MAX_OVERFLOW
)


class DatabaseConnection:

    def __init__(self):

        if not DATABASE_USER or not DATABASE_PASSWORD:

            raise ValueError(
                "Database username or password is missing"
            )

        self.engine = self._create_engine()

    # -----------------------------------------
    # CREATE POSTGRESQL ENGINE
    # -----------------------------------------

    def _create_engine(self):

        database_url = URL.create(

            drivername="postgresql+psycopg",

            username=DATABASE_USER,

            password=DATABASE_PASSWORD,

            host=DATABASE_HOST,

            port=DATABASE_PORT,

            database=DATABASE_NAME
        )

        engine = create_engine(

            database_url,

            pool_size=DB_POOL_SIZE,

            max_overflow=DB_MAX_OVERFLOW,

            pool_pre_ping=True,

            pool_recycle=1800,

            pool_timeout=10,

            connect_args={

                "connect_timeout":
                    DATABASE_CONNECT_TIMEOUT,

                "options": (
                    "-c default_transaction_read_only=on "
                    f"-c statement_timeout="
                    f"{QUERY_TIMEOUT_SECONDS * 1000} "
                    "-c search_path=public"
                )
            },

            echo=False
        )

        return engine

    # -----------------------------------------
    # TEST DATABASE CONNECTION
    # -----------------------------------------

    def test_connection(self):

        with self.engine.connect() as connection:

            result = connection.exec_driver_sql(
                """
                SELECT
                    current_database(),
                    current_user,
                    version()
                """
            ).one()

            print("Database:", result[0])

            print("User:", result[1])

            print("Version:", result[2])

            return True

    # -----------------------------------------
    # GET ENGINE
    # -----------------------------------------

    def get_engine(self):

        return self.engine

    # -----------------------------------------
    # CLOSE CONNECTION POOL
    # -----------------------------------------

    def close(self):

        self.engine.dispose()


if __name__ == "__main__":

    database = DatabaseConnection()

    try:

        database.test_connection()

    finally:

        database.close()
