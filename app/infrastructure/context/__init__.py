from app.infrastructure.context.mongodb_context import MongoDBContext
from app.infrastructure.context.mssql_context import MSSQLContext
from app.infrastructure.context.mysql_context import MySQLContext
from app.infrastructure.context.postgresql_context import PostgreSQLContext


def get_db_context(db_type: str):
    db_type = db_type.lower()
    match db_type:
        case "mssql":
            return MSSQLContext()
        case "mysql":
            return MySQLContext()
        case "postgresql":
            return PostgreSQLContext()
        case "mongodb":
            return MongoDBContext()
        case _:
            raise ValueError(f"Unsupported DB type: {db_type}")
