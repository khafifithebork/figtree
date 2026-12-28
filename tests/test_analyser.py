"""Tests on a tiny made-up shop: orders needs stock, and stock needs nobody."""

import pytest

from figtree.cli import report
from figtree.code_map import build_map, module_name
from figtree.java_reader import read_folder, read_source

SHOP = {
    "modules/stock/Product.java": """
        package shop.modules.stock;
        @Entity
        @Table(name = "products")
        public class Product { private int quantity; }
    """,
    "modules/stock/ProductRepository.java": """
        package shop.modules.stock;
        public interface ProductRepository extends JpaRepository<Product, Long> {}
    """,
    "modules/stock/StockService.java": """
        package shop.modules.stock;
        public class StockService {
            private final ProductRepository products;
            void remove(Long id) { products.findById(id); }
        }
    """,
    "modules/orders/OrderService.java": """
        package shop.modules.orders;
        import java.util.List;
        import shop.modules.stock.StockService;
        public class OrderService {
            private final StockService stock;
            void order(Long id) { stock.remove(id); this.stock.remove(id); }
        }
    """,
    "modules/reports/Report.java": """
        package shop.modules.reports;
        import shop.modules.stock.*;
        public class Report { private ProductRepository products; }
    """,
    "security/Login.java": """
        package shop.security;
        public class Login {}
    """,
}


@pytest.fixture
def shop(tmp_path):
    for name, source in SHOP.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source)
    return build_map(read_folder(tmp_path), "shop.modules")


def test_modules_come_from_packages(shop):
    assert dict(shop.graph.nodes(data="classes")) == {
        "stock": 3,
        "orders": 1,
        "reports": 1,
        "(security)": 1,
    }


def test_orders_needs_stock_but_not_the_reverse(shop):
    assert shop.graph.edges["orders", "stock"] == {"imports": 1, "calls": 2}
    assert not shop.graph.has_edge("stock", "orders")


def test_wildcard_import_counts_only_the_classes_used(shop):
    assert shop.graph.edges["reports", "stock"] == {"imports": 1, "calls": 0}


def test_table_use_is_found_through_the_repository(shop):
    [table] = shop.tables
    assert (table.name, table.owner, table.used_by) == ("products", "stock", {"reports"})


def test_static_import_points_to_the_class():
    java_class = read_source(b"package a; import static shop.Prices.TAX; class B {}")
    assert java_class.imports == ["shop.Prices"]


def test_file_without_a_class_is_skipped():
    assert read_source(b"package shop;") is None


def test_module_name():
    assert module_name("shop.modules.stock.service", "shop.modules") == "stock"
    assert module_name("shop.security", "shop.modules") == "(security)"
    assert module_name("shop", "shop.modules") == "(root)"


def test_report_lists_the_easiest_module_first(shop):
    text = report(shop)
    assert text.index("orders") < text.index("stock")
    assert "products" in text
