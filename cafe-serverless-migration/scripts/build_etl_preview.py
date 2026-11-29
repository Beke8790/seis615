import argparse
import json
import uuid
from decimal import Decimal, ROUND_HALF_UP

NS = uuid.UUID("12345678-1234-5678-1234-567812345678")


def D(value):
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def decimal_default(obj):
    if isinstance(obj, Decimal):
        # Emit as JSON number for migrate_data.py parse_float=Decimal
        return float(obj)
    raise TypeError(type(obj).__name__)


def load_export(path):
    groups, products, orders, items = {}, {}, [], []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            t = row.get("_table")
            if t == "product_group":
                groups[int(row["product_group_number"])] = row["product_group_name"]
            elif t == "product":
                products[int(row["id"])] = row
            elif t == "order":
                orders.append(row)
            elif t == "order_item":
                items.append(row)
    return groups, products, orders, items


def transform(groups, products, orders, items, attribution="LEGACY"):
    out = []
    # Menu products
    for pid, p in sorted(products.items()):
        pg = int(p["product_group"])
        out.append({
            "PK": "MENU",
            "SK": f"PRODUCT#{pid}",
            "entityType": "PRODUCT",
            "productId": str(pid),
            "sourceProductId": pid,
            "name": p["product_name"],
            "description": p["description"],
            "price": D(p["price"]),
            "productGroupNumber": pg,
            "productGroupName": groups.get(pg, ""),
            "imageUrl": p["image_url"],
            "active": True,
        })
    # Orders
    items_by_order = {}
    for it in items:
        items_by_order.setdefault(int(it["order_number"]), []).append(it)
    for o in sorted(orders, key=lambda x: int(x["order_number"])):
        on = int(o["order_number"])
        order_id = str(uuid.uuid5(NS, f"cafe-legacy-order-{on}"))
        created_at = str(o["order_date_time"]).replace(" ", "T") + "Z"
        order_items = []
        total = Decimal("0.00")
        for it in sorted(items_by_order.get(on, []), key=lambda x: int(x["order_item_number"])):
            src_pid = it.get("product_id")
            prod = products.get(int(src_pid)) if src_pid is not None else None
            line_total = D(it["amount"])
            qty = int(it["quantity"]) if it.get("quantity") is not None else 0
            unit_price = D(prod["price"]) if prod else (line_total / qty if qty else line_total)
            total += line_total
            order_items.append({
                "lineNumber": int(it["order_item_number"]),
                "productId": str(src_pid) if src_pid is not None else None,
                "sourceProductId": src_pid,
                "name": prod["product_name"] if prod else None,
                "quantity": qty,
                "unitPrice": unit_price,
                "lineTotal": line_total,
            })
        src_total = D(o["amount"])
        if total != src_total:
            raise ValueError(f"Order {on} total mismatch: source={src_total} items={total}")
        customer_id = "LEGACY" if attribution == "LEGACY" else attribution
        order = {
            "PK": f"ORDER#{order_id}",
            "SK": "METADATA",
            "GSI1PK": f"ORDER#{order_id}",
            "GSI1SK": "METADATA",
            "GSI2PK": f"CUSTOMER#{customer_id}",
            "GSI2SK": f"ORDER#{created_at}#{order_id}",
            "entityType": "ORDER",
            "orderId": order_id,
            "sourceOrderNumber": on,
            "customerId": customer_id,
            "customerType": "LEGACY" if customer_id == "LEGACY" else "MAPPED",
            "attributionStatus": "APPROVED_BY_USER" if customer_id == "LEGACY" else "MAPPED",
            "migrated": True,
            "createdAt": created_at,
            "status": "MIGRATED_LEGACY",
            "items": order_items,
            "total": src_total,
            "currency": "USD",  # from /cafe/currency in legacy; verify live value before prod
        }
        out.append(order)
        customer_index = {**order, "PK": f"CUSTOMER#{customer_id}", "SK": f"ORDER#{created_at}#{order_id}"}
        out.append(customer_index)
    return out


def main():
    ap = argparse.ArgumentParser(description="Build preview-only DynamoDB JSONL from read-only cafe_db export.")
    ap.add_argument("--source", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--summary-out", required=True)
    ap.add_argument("--attribution", default="LEGACY")
    args = ap.parse_args()

    groups, products, orders, items = load_export(args.source)
    ddb_items = transform(groups, products, orders, items, attribution=args.attribution)
    with open(args.out, "w", encoding="utf-8") as f:
        for item in ddb_items:
            f.write(json.dumps(item, default=decimal_default) + "\n")

    summary = {
        "status": "PREVIEW_ONLY_NO_WRITES",
        "source_counts": {"product_group": len(groups), "product": len(products), "order": len(orders), "order_item": len(items)},
        "ddb_item_count": len(ddb_items),
        "ddb_counts_by_entityType": {},
        "attribution": args.attribution,
        "notes": [
            "Legacy orders attributed to CUSTOMER#LEGACY; attribution approved by user in chat (no fabricated customer ownership).",
            "Currency defaulted to USD for preview; verify live /cafe/currency before production load.",
            "No DynamoDB writes performed."
        ],
    }
    for item in ddb_items:
        et = item.get("entityType", "INDEX")
        summary["ddb_counts_by_entityType"][et] = summary["ddb_counts_by_entityType"].get(et, 0) + 1
    with open(args.summary_out, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()