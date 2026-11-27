"""bled.guard: the database side of the guard (PostgreSQL). Core = bled/guard/sql/core.sql + seal.sql (no product names); a product supplies hooks (see core.sql header).
Example product: examples/notes/db/product.sql. Entry point: python -m bled.guard (install | check | attack | gen-checks)."""
