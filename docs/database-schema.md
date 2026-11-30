# Database schema

All entity IDs are random 32-character identifiers. Monetary values are **integer paise**. Timestamps are UTC. The initial migration freezes the schema independently from future model changes.

| Table | Purpose / constraints |
|---|---|
| users | Optional future account identity, name and nullable phone |
| categories | Unique category name |
| products | Brand, description, category FK, image URL, active flag and multilingual search aliases |
| product_variants | Product FK, unique SKU, positive normalized size, g/ml unit, nonnegative price, active flag |
| inventory | Unique variant FK, nonnegative available/reserved quantity |
| shopping_sessions | Optional user FK, unique SHA-256 bearer-token hash, language and active status |
| carts | Unique shopping-session FK, optional user FK, status |
| cart_items | Unique cart + variant, positive pack quantity, unit price snapshot |
| orders | Session ownership FK, optional user FK, unique public number, status, backend-calculated subtotal/total |
| order_items | Order/variant FKs, immutable name/size/price snapshots, quantities and line totals |
| returns | Unique order FK (one full-order return), reason and status |
| confirmations | Session FK, action, exact JSON snapshot, expiry, persisted execution result |
| tool_receipts | Unique session + call ID, argument fingerprint, persisted result |

Products have variants; variants have one inventory row; orders have historical line items. Foreign keys and indexes cover catalogue relationships, carts, session orders and confirmation lookups. Created/updated fields are on mutable commerce entities; immutable items/receipts use their owning record's lifecycle.

Inventory is not reserved by cart additions. Every cart edit checks stock. Checkout performs conditional stock decrements and writes order/items/confirmation result in one transaction. SQLite `BEGIN IMMEDIATE` serializes writers. PostgreSQL session row locks serialize operations for a guest; conditional stock updates guard cross-session contention. A failure rolls the entire transaction back.

Cart reads use current catalogue prices. A checkout proposal binds the complete cart representation, including stock and price. Any change requires fresh review. Cancellation only accepts `confirmed` orders and restores stock once; delivery is an explicit demo action. Return requests only accept `delivered` orders and never claim a refund.

Revision `0002` adds `checkout_drafts` (one per session), `reviews` (stars 1–5; one per guest/product, unique demo seed key), `order_events` (timestamped stages), and `support_tickets` (session-owned complaints with status/resolution). Orders also preserve billing name, delivery address, COD payment method, shipping, discount and coupon code. Existing order rows retain totals with default empty address and zero new fee fields.
