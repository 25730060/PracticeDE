from dataclasses import dataclass, field
import uuid


@dataclass
class Product:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    qty: float = 0.0
    price: float = 0.0

    def isAvailable(self):
        return self.qty > 0.0
