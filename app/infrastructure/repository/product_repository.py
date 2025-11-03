import datetime
from app.domain.product import Product
from app.infrastructure.context.base_context import BaseContext
from app.infrastructure.model.product_model import ProductModel


class ProductRepository:
    def __init__(this, context: BaseContext):
        this.context = context

    def Insert(this, product: Product):
        session = this.context.get_session()
        entity = ProductModel(
            id=product.id,
            name=product.name,
            qty=product.qty,
            price=product.price,
            created_at=datetime.now(datetime.timezone.utc),
            deleted=False,
        )
        session.add(entity)
        session.commit()
        session.close()
        return product

    def Update(this, product: Product):
        session = this.context.get_session()
        entity = session.query(ProductModel).filter_by(id=product.id).first()
        if not entity:
            session.close()
            return None
        entity.name = product.name
        entity.qty = product.qty
        entity.price = product.price
        session.refresh(entity)
        session.commit()
        session.close()
        return product

    def GetAll(this, name: str = None):
        session = this.context.get_session()
        query = session.query(ProductModel)
        if name is not None:
            query = query.filter(ProductModel.name.ilike(f"%{name}%"))

        raw = query.all()
        session.close()
        return [Product(id=m.id, name=m.name, price=m.price, qty=m.qty) for m in raw]

    def GetById(this, id: str):
        session = this.context.get_session()
        entity = session.get(ProductModel, id)
        session.close()
        return Product(
            id=entity.id, name=entity.name, price=entity.price, sqtytock=entity.qty
        )

    def Delete(this, id: str):
        session = this.context.get_session()
        entity = session.get(ProductModel, id)
        if entity:
            session.delete(entity)
        session.close()
