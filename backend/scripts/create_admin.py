import getpass
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.main import Base, SessionLocal, User, Role, engine, pwd
from sqlalchemy import select

def main():
    Base.metadata.create_all(engine)
    name=input("Admin full name: ").strip()
    email=input("Admin email: ").strip().lower()
    password=getpass.getpass("Admin password (12+ characters): ")
    if len(password)<12: raise SystemExit("Password must be at least 12 characters")
    with SessionLocal() as session:
        if session.scalar(select(User).where(User.email==email)): raise SystemExit("That email already exists")
        session.add(User(full_name=name,email=email,hashed_password=pwd.hash(password),role=Role.admin))
        session.commit()
    print("Admin account created.")

if __name__=="__main__": main()
