from dataclasses import dataclass


@dataclass
class Product:
    product_id: str
    sku: str
    name: str
    category: str
    price_cents: int
    stock: int
    active: bool = True

    def clone(self) -> "Product":
        return Product(
            product_id=self.product_id,
            sku=self.sku,
            name=self.name,
            category=self.category,
            price_cents=self.price_cents,
            stock=self.stock,
            active=self.active,
        )
