import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import inspect, text
from app.main import engine

def main():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
        print("Database connection: OK")
        print("Alembic revision:",connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none())
        print("Tables:",", ".join(inspect(connection).get_table_names()))

if __name__=="__main__":main()
