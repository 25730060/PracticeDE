from sqlalchemy import Boolean, Column, DateTime, String, Integer, Float
from app.infrastructure.context.base_context import Base


class ProductModel(Base):
    __tablename__ = "products"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    qty = Column(Float, nullable=False)
    price = Column(Float, nullable=False)
    created_at = Column(DateTime, nullable=False)
    deleted = Column(Boolean, nullable=False)
