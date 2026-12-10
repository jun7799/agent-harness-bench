"""Product catalog service with read-through caching."""

from shopcore.exceptions import NotFoundError, ValidationError
from shopcore.models import Product
from shopcore.storage import AuditStore, CacheLayer, MemoryDB
from shopcore.utils import validate_positive_int


class ProductService:
    def __init__(
        self,
        db: MemoryDB,
        cache: CacheLayer | None = None,
        audit: AuditStore | None = None,
    ) -> None:
        self.db = db
        self.cache = cache if cache is not None else CacheLayer()
        self.audit = audit

    def create_product(
        self,
        product_id: str,
        sku: str,
        name: str,
        category: str,
        price_cents: int,
        stock: int,
    ) -> Product:
        validate_positive_int(price_cents, "price_cents")
        if stock < 0:
            raise ValidationError("stock cannot be negative")
        product = Product(
            product_id=product_id,
            sku=sku.strip(),
            name=name.strip(),
            category=category.strip(),
            price_cents=price_cents,
            stock=stock,
        )
        self.db.save_product(product)
        self.cache.delete_prefix("category:")
        return product

    def get_product(self, product_id: str) -> Product:
        cache_key = f"product:{product_id}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached.clone()
        product = self.db.get_product(product_id)
        if product is None:
            raise NotFoundError(f"Product not found: {product_id}")
        self.cache.set(cache_key, product.clone())
        return product

    def list_by_category(self, category: str) -> list[Product]:
        cache_key = f"category:{category}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return [p.clone() for p in cached]
        products = self.db.list_products(category=category)
        self.cache.set(cache_key, [p.clone() for p in products])
        return products

    def update_price(self, product_id: str, new_price_cents: int) -> Product:
        validate_positive_int(new_price_cents, "new_price_cents")
        product = self.db.get_product(product_id)
        if product is None:
            raise NotFoundError(f"Product not found: {product_id}")
        old_price = product.price_cents
        product.price_cents = new_price_cents
        self.db.save_product(product)
        self.cache.delete(f"prod:{product_id}")
        self.cache.delete_prefix("category:")
        if self.audit:
            self.audit.append(
                "PRICE_UPDATED",
                "product",
                product_id,
                {"old_price_cents": old_price, "new_price_cents": new_price_cents},
            )
        return product

    def adjust_stock(self, product_id: str, delta: int) -> Product:
        product = self.db.get_product(product_id)
        if product is None:
            raise NotFoundError(f"Product not found: {product_id}")
        next_stock = product.stock + delta
        if next_stock < 0:
            raise ValidationError("Resulting stock cannot be negative")
        product.stock = next_stock
        self.db.save_product(product)
        self.cache.delete(f"product:{product_id}")
        self.cache.delete_prefix("category:")
        return product
