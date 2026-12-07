from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, Text

from app.persistence.db import Base


class User(Base):
    __tablename__ = "user_info"
    name = Column(String, primary_key=True)
    age = Column(Integer, nullable=True)
    gender = Column(String, nullable=True)
    email = Column(String, unique=True)
    hashed_password = Column(String)


class TestHistory(Base):
    __tablename__ = "test_history"
    test_id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(DateTime, default=datetime.now, nullable=False)
    user_name = Column(String(50), nullable=False)
    encrypted_session_data = Column(Text, nullable=False)
    encrypted_final_report = Column(Text, nullable=False)
