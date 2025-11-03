from abc import ABC, abstractmethod
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base, Session

Base = declarative_base()


class BaseContext(ABC):

    def init(this, connectionString):
        this.connection = connectionString
        this.engine = create_engine(connectionString, echo=True)
        this.SessionLocal = sessionmaker(bind=this.engine)

    @abstractmethod
    def create_instance(this):
        pass

    def get_session(this) -> Session:
        return this.SessionLocal
