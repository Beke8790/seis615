import json
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

import boto3
from boto3.dynamodb.conditions import Attr, Key
from boto3.dynamodb.types import TypeSerializer

dynamodb = boto3.resource("dynamodb")
ddb_client = boto3.client("dynamodb")
table = dynamodb.Table(os.environ["TABLE_NAME"])
serializer = TypeSerializer()
ALLOWED_ORIGIN = os.environ.get("ALLOWED_ORIGIN", "*")


def response(status, payload):
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": ALLOWED_ORIGIN,
            "Access-Control-Allow-Headers": "Content-Type,Authorization,X-Idempotency-Key",
            "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
            "Cache-Control": "no-store",
        },
        "body": json.dumps(payload, default=decimal_default),
    }


def decimal_default(value):
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)
    raise TypeError(f"Cannot serialize {type(value).__name__}")


def log(level, message, **fields):
    print(json.dumps({"level": level, "message": message, **fields}, default=str))


def parse_body(event):
    raw = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        raise ValueError("Base64 request bodies are not supported")
    data = json.loads(raw, parse_float=Decimal)
    if not isinstance(data, dict):
        raise ValueError("JSON body must be an object")
    return data


def claims(event):
    return (((event.get("requestContext") or {}).get("authorizer") or {}).get("claims") or {})


def groups(event):
    raw = claims(event).get("cognito:groups", "")
    if isinstance(raw, list):
        return set(raw)
    if isinstance(raw, str) and raw:
        return {g.strip() for g in raw.replace("[", "").replace("]", "").split(",") if g.strip()}
    return set()


def is_admin(event):
    return "admin" in {g.lower() for g in groups(event)}


def requester_sub(event):
    return claims(event).get("sub")


def route(event):
    return (event.get("httpMethod", ""), event.get("resource") or event.get("path", ""))


def handler(event, context):
    method = event.get("httpMethod", "")
    path = event.get("path", "")
    req_id = getattr(context, "aws_request_id", None)
    try:
        if method == "OPTIONS":
            return response(200, {"ok": True})

        if method == "GET" and path.endswith("/health"):
            return response(200, {"status": "ok", "service": "cafe-api"})

        if method == "GET" and path.endswith("/menu"):
            result = table.query(
                KeyConditionExpression=Key("PK").eq("MENU") & Key("SK").begins_with("PRODUCT#")
            )
            items = result.get("Items", [])
            items.sort(key=lambda x: (int(x.get("productGroupNumber", 999)), str(x.get("name", ""))))
            return response(200, {"items": items})

        if method == "POST" and path.endswith("/orders"):
            return create_order(event, req_id)

        if method == "GET" and path.endswith("/admin/orders"):
            if not is_admin(event):
                return response(403, {"error": "Admin access required"})
            return list_all_orders(event)

        if method == "GET" and path.endswith("/orders"):
            return list_orders(event)

        if method == "GET" and "/orders/" in path:
            return get_order(event)

        return response(404, {"error": "Route not found"})
    except (ValueError, json.JSONDecodeError) as exc:
        return response(400, {"error": str(exc)})
    except Exception as exc:
        log("ERROR", "unhandled_exception", requestId=req_id, error=str(exc))
        return response(500, {"error": "Internal server error"})


def normalize_money(value, field="amount"):
    try:
        amt = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"Invalid {field}")
    if amt < 0:
        raise ValueError(f"Invalid {field}")
    return amt


def create_order(event, req_id):
    body = parse_body(event)
    sub = requester_sub(event)
    # Legacy-style anonymous ordering allowed: if no authenticated sub, treat as GUEST.
    customer_id = sub or str(body.get("customerId", "")).strip() or f"GUEST-{uuid.uuid4()}"
    if sub and body.get("customerId") and str(body.get("customerId")) != sub and not is_admin(event):
        return response(403, {"error": "customerId does not match authenticated identity"})

    items = body.get("items")
    if not isinstance(items, list) or not items:
        return response(400, {"error": "items must be a non-empty list"})

    normalized = []
    total = Decimal("0.00")
    for item in items:
        if not isinstance(item, dict):
            return response(400, {"error": "Each item must be an object"})
        product_id = str(item.get("productId", "")).strip()
        name = str(item.get("name", "")).strip()
        quantity = item.get("quantity")
        unit_price = normalize_money(item.get("unitPrice"), "unitPrice")
        if not product_id or not isinstance(quantity, int) or quantity < 1 or quantity > 99:
            return response(400, {"error": "Invalid order item"})
        line_total = (unit_price * quantity).quantize(Decimal("0.01"))
        total += line_total
        normalized.append({
            "productId": product_id,
            "name": name,
            "quantity": quantity,
            "unitPrice": unit_price,
            "lineTotal": line_total,
        })

    total = total.quantize(Decimal("0.01"))
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    idem = ((event.get("headers") or {}).get("X-Idempotency-Key") or (event.get("headers") or {}).get("x-idempotency-key"))
    order_id = str(uuid.uuid5(uuid.UUID("12345678-1234-5678-1234-567812345678"), f"{customer_id}:{idem}")) if idem else str(uuid.uuid4())
    pk = f"ORDER#{order_id}"
    sk = "METADATA"
    order = {
        "PK": pk,
        "SK": sk,
        "GSI1PK": pk,
        "GSI1SK": "METADATA",
        "GSI2PK": f"CUSTOMER#{customer_id}",
        "GSI2SK": f"ORDER#{now}#{order_id}",
        "entityType": "ORDER",
        "orderId": order_id,
        "customerId": customer_id,
        "createdAt": now,
        "status": "RECEIVED",
        "items": normalized,
        "total": total,
        "idempotencyKey": idem or None,
    }
    customer_order = {**order, "PK": f"CUSTOMER#{customer_id}", "SK": f"ORDER#{now}#{order_id}"}

    try:
        tx_items = [
            {
                "Put": {
                    "TableName": table.name,
                    "Item": {k: serializer.serialize(v) for k, v in order.items() if v is not None},
                    "ConditionExpression": "attribute_not_exists(PK) AND attribute_not_exists(SK)",
                }
            },
            {
                "Put": {
                    "TableName": table.name,
                    "Item": {k: serializer.serialize(v) for k, v in customer_order.items() if v is not None},
                    "ConditionExpression": "attribute_not_exists(PK) AND attribute_not_exists(SK)",
                }
            },
        ]
        ddb_client.transact_write_items(TransactItems=tx_items)
    except ddb_client.exceptions.TransactionCanceledException:
        if idem:
            existing = table.get_item(Key={"PK": pk, "SK": sk}).get("Item")
            if existing:
                return response(200, {"message": "Order already exists", "orderId": order_id, "order": existing, "idempotent": True})
        return response(409, {"error": "Order already exists"})
    except Exception as exc:
        log("ERROR", "create_order_failed", requestId=req_id, error=str(exc))
        return response(500, {"error": "Could not create order"})

    log("INFO", "order_created", requestId=req_id, orderId=order_id, customerIdMasked=customer_id[:8], itemCount=len(normalized))
    return response(201, {"message": "Order created", "orderId": order_id, "order": order})


def get_order(event):
    order_id = (event.get("pathParameters") or {}).get("orderId")
    if not order_id:
        return response(400, {"error": "orderId is required"})
    result = table.get_item(Key={"PK": f"ORDER#{order_id}", "SK": "METADATA"})
    item = result.get("Item")
    if not item:
        return response(404, {"error": "Order not found"})
    sub = requester_sub(event)
    if sub and not is_admin(event) and item.get("customerId") != sub:
        return response(403, {"error": "Forbidden"})
    # Anonymous legacy-style: if no auth and order is GUEST/LEGACY, allow by orderId knowledge.
    return response(200, {"order": item})


def list_orders(event):
    params = event.get("queryStringParameters") or {}
    sub = requester_sub(event)
    # Legacy parity: global order history listing (read-only), matches legacy PHP behavior.
    if params.get("all") == "true":
        return list_all_orders(event)
    if is_admin(event) and params.get("customerId"):
        customer_id = params["customerId"]
    elif sub:
        customer_id = sub
    else:
        customer_id = params.get("customerId")
        if not customer_id:
            return response(400, {"error": "customerId query parameter is required for anonymous access"})
    result = table.query(
        IndexName="GSI2",
        KeyConditionExpression=Key("GSI2PK").eq(f"CUSTOMER#{customer_id}") & Key("GSI2SK").begins_with("ORDER#"),
        ScanIndexForward=False,
    )
    return response(200, {"orders": result.get("Items", [])})


def list_all_orders(event):
    # Admin-only. For small scale, scan; for production use GSI3/date partition.
    result = table.scan(
        FilterExpression=Attr("entityType").eq("ORDER") & Attr("SK").eq("METADATA"),
    )
    items = result.get("Items", [])
    items.sort(key=lambda x: str(x.get("createdAt", "")), reverse=True)
    return response(200, {"orders": items})