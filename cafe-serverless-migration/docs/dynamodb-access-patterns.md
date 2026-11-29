# Initial DynamoDB access-pattern hypotheses

These are hypotheses to validate against the actual PHP code and SQL schema.

| ID | Access pattern | Candidate key |
|---|---|---|
| AP-01 | List active menu products | PK=MENU, SK begins PRODUCT# |
| AP-02 | Get a product | PK=MENU, SK=PRODUCT#id |
| AP-03 | Create order | Put order metadata and customer history item |
| AP-04 | Get order by ID | GSI1PK=ORDER#id, GSI1SK=METADATA |
| AP-05 | List customer order history | GSI2PK=CUSTOMER#id, GSI2SK begins ORDER# |
| AP-06 | Update order status | Conditional update on PK=ORDER#id, SK=METADATA |

Do not finalize this model until you inspect the app. Determine whether the existing app needs:
- menu categories/search/sort;
- guest checkout or customer lookup;
- order status transitions and cancellation;
- order items and historical product prices;
- admin reporting, date ranges, and aggregate totals;
- transaction/uniqueness guarantees;
- user authentication and authorization.
