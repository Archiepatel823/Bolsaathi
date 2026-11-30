# Expanded demo: shopping, reviews, checkout and support

## Updating an existing installation

Migration `0002` adds reviews, checkout drafts, tracking events, support tickets and order address/payment/discount fields. It preserves existing tables and orders, with safe defaults for old orders. From `backend`, using the repaired environment:

```powershell
.venv313/Scripts/python -m alembic upgrade head
.venv313/Scripts/python -m app.database.seed
```

Do not delete tables or reset the Alembic marker. Seeding is idempotent: 24 products, 48 variants and 72 sample reviews. It does not reset existing inventory or guest reviews. Prices and reviews are illustrative demo data. The configured Supabase schema was inspected read-only during development and already contained revision `0002`, all expected columns and these seed counts.

Restart the backend and Vite, reload the browser, and start a fresh voice conversation so the new system instructions and tools take effect. If you use a custom instruction file, remove contradictory old instructions that say checkout can only ever be confirmed by a button.

## Suggested demonstration

1. Say **“Mujhe aata chahiye.”** Saathi searches the catalogue and is instructed to describe all three matching brands, their available sizes/prices, descriptions and star averages/counts. Choose the brand and pack size explicitly. Product cards show ratings, and their review button opens sample/user comments and a 1–5 star editor. One guest review per product can be updated; these are not verified-purchase reviews.
2. Add other products or say **“Do aur packet add kar do”** with a clear current product. Check the basket. Pack count is distinct from the size of each pack.
3. Say **“Ab order kar do.”** Saathi retrieves the itemized checkout and is instructed to speak every product, description, size, count, per-pack price and line total, followed by subtotal, delivery fee, discount, extra charges and grand total.
4. Provide the billing name and a complete delivery address when asked. The assistant states that payment is **cash on delivery for security**, and that this is a simulation with no actual cash collection. The backend requires nonempty meaningful name/address fields; the agent asks for house/street, area, city and PIN. There is no postal-address validation service.
5. The assistant lists eligible coupons and savings and asks which to use. Say **“Mujhe nahi pata, best laga do”** for backend-selected maximum savings. Use “no coupon” to decline. The final quote contains the selected code and exact total.
6. After the final spoken summary finishes, say **“confirm order”**, **“order confirm kardo”**, **“order confirm kar do”**, or **“ऑर्डर कन्फर्म कर दो”**. Alternatively press **Confirm / पुष्टि करें**. An early confirmation only continues information collection. After the final total is known, a fresh explicit confirmation is required; choosing the best coupon alone does not place the order.
7. In **My orders → Developer demo controls**, advance through **confirmed → packed → dispatched → out for delivery → delivered**. Ask **“Mera order kahan tak pahuncha?”** after each advance. Tracking tools retrieve current persisted stages and timestamped events; no background timer or external courier changes status.
8. Say **“Mere milk packet mein problem hai, complaint file karni hai.”** Explain the issue and identify the order if relevant. Saathi files a persistent complaint and reads its reference/status. The **Support** tab offers the same workflow manually. Open its **Developer demo controls**, mark investigating, enter a simulated resolution, and mark resolved. Ask the assistant for complaint status again to hear the recorded resolution. No real refund, replacement or support notification is sent.

Developer demo controls are scoped to the current guest's orders and tickets. They are not a production admin console and are intentionally excluded from the agent's tools. Cancellation is allowed before dispatch, and returns require delivered status.

## Fees and coupons

All arithmetic uses integer paise. Delivery is ₹40 below an item subtotal of ₹499, and free from ₹499. Extra charges are ₹0. Exactly one coupon can apply; percentage discounts are calculated on the item subtotal before shipping and rounded down to paise.

| Coupon | Eligibility | Savings |
|---|---|---|
| SAATHI5 | Any nonempty basket | 5% of items, maximum ₹50 |
| SAVE30 | Items ≥ ₹300 | ₹30 |
| BASKET10 | Items ≥ ₹500 | 10% of items, maximum ₹100 |
| FREESHIP | Items ≥ ₹200 and delivery fee is nonzero | Entire delivery fee |

Automatic selection compares actual savings, including shipping. The final quote is invalidated by changes to product prices/packs, name/address or the resulting coupon/charges. Stock is checked atomically on execution. Historical orders keep their original totals and delivery details.

## Voice consent and performance

`place_order` only creates a quote/proposal. The browser sends `review_ready` for that proposal after the model finishes and the PCM playback queue drains. The backend then accepts an exact explicit phrase observed in user transcription/text; a model-supplied boolean cannot approve the order. Interruption before review completion requires a new spoken summary or the Confirm button. Cancellation and returns still use the button. Spoken consent depends on correct provider transcription; unclear input is rejected rather than guessed.

Catalogue queries eager-load products/inventory and aggregate ratings once instead of issuing per-card queries. A regression test caps the 48-variant catalogue at five SQL statements (including SQLite transaction/authentication). Read-only commerce calls do not acquire a PostgreSQL session row write lock. Cart edits use the returned basket directly and do not refetch catalogue/history. A browser test asserts exactly one API request for an add-to-cart action. Actual Supabase latency still depends on network/region and was not benchmarked.

## New API endpoints and tools

| REST | Purpose |
|---|---|
| GET /api/v1/checkout | Itemized quote, missing details and eligible coupons |
| PUT /api/v1/checkout/delivery | `{billing_name, delivery_address}` |
| GET /api/v1/checkout/coupons | Eligible codes with actual savings and best code |
| PUT /api/v1/checkout/coupon | `{code}`: code, `AUTO` or `NONE` |
| GET /api/v1/products/{id}/reviews | Ratings and sample/guest reviews |
| PUT /api/v1/products/{id}/reviews | `{stars, comment}` creates/updates own review |
| POST /api/v1/orders/{id}/advance-stage | Advance one simulated stage; UI only |
| POST /api/v1/support/tickets | `{category, description, order_id?}` |
| GET /api/v1/support/tickets | Guest-owned tickets |
| GET /api/v1/support/tickets/{id} | Current status and resolution |
| PATCH /api/v1/support/tickets/{id} | `{status, resolution}`; UI demo resolution |

`POST /orders` now returns `checkout_required` with a quote until name, address and coupon decision exist. Once ready it returns the confirmation proposal. The UI opens the checkout form from **Review demo order** and displays actionable errors inside dialogs.

Added Gemini tools: `get_checkout_summary`, `set_delivery_details`, `get_eligible_coupons`, `apply_coupon`, `confirm_order`, `get_product_reviews`, `submit_review`, `file_complaint`, `get_support_tickets`, `get_complaint_status`. `confirm_order` is independently gated by observed consent. All other mutations retain schema validation, session ownership and transaction boundaries.

Verification: 38 backend tests, six Chrome browser scenarios (test locators corrected and affected scenarios rerun), production build and Alembic drift check pass. The new spoken demo scripts have deterministic tool/consent tests, but have not been exercised with actual live multilingual audio during this change; microphone recognition and wording need a real demonstration run.
