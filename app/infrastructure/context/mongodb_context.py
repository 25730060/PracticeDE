from app.infrastructure.context.base_context import BaseContext, Base 


class MongoDBContext(BaseContext):
    def init(this):
        super().init("")

    def create_instance(this):
        Base.metadata.create_all(bind=this.engine)
