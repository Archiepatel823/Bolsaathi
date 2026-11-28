from __future__ import annotations

import base64
import json
import os
import re
import sqlite3
import uuid
import wave
from io import BytesIO
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ValidationError

load_dotenv()
APP_DIR = Path(__file__).resolve().parent
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./bolsaathi.db")
USE_POSTGRES = DATABASE_URL.startswith(("postgresql://", "postgres://"))
DB_PATH = DATABASE_URL.removeprefix("sqlite:///")
if not USE_POSTGRES and not Path(DB_PATH).is_absolute():
    DB_PATH = str((APP_DIR / DB_PATH).resolve())
if not USE_POSTGRES: Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
ORIGINS = [x.strip() for x in os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").split(",") if x.strip()]

PRODUCTION = os.getenv("APP_ENV", "development").lower() == "production"
app = FastAPI(title="BolSaathi API", version="1.0.0", description="Voice-first demo shopping assistant", docs_url=None if PRODUCTION else "/docs", redoc_url=None if PRODUCTION else "/redoc")
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_credentials=False, allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Content-Type", "X-Session-ID"])


@app.middleware("http")
async def security_headers(request, call_next):
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Referrer-Policy"]="same-origin"
    response.headers["Permissions-Policy"]="camera=(), geolocation=(), microphone=(self)"
    return response


@contextmanager
def db():
    if USE_POSTGRES:
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError("Install psycopg to use PostgreSQL DATABASE_URL") from exc
        class PostgresAdapter:
            def __init__(self, connection): self.connection=connection; self.total_changes=0
            def execute(self, sql, params=()):
                cursor=self.connection.execute(sql.replace("?", "%s"), params)
                self.total_changes += max(cursor.rowcount, 0)
                return cursor
            def executemany(self, sql, params):
                cursor=self.connection.cursor()
                cursor.executemany(sql.replace("?", "%s"), params)
                self.total_changes += max(cursor.rowcount, 0)
                return cursor
            def commit(self): return self.connection.commit()
            def rollback(self): return self.connection.rollback()
            def close(self): return self.connection.close()
        conn = PostgresAdapter(psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=10))
    else:
        conn = sqlite3.connect(DB_PATH, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with db() as c:
        schema = """
        CREATE TABLE IF NOT EXISTS products(id TEXT PRIMARY KEY,name TEXT NOT NULL,brand TEXT NOT NULL,category TEXT NOT NULL,price REAL NOT NULL,unit TEXT NOT NULL,stock INTEGER NOT NULL,description TEXT NOT NULL,aliases TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS cart_items(id TEXT PRIMARY KEY,session_id TEXT NOT NULL,product_id TEXT NOT NULL REFERENCES products(id),quantity INTEGER NOT NULL CHECK(quantity>0),UNIQUE(session_id,product_id));
        CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,session_id TEXT NOT NULL,status TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,total REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS order_items(id TEXT PRIMARY KEY,order_id TEXT NOT NULL REFERENCES orders(id),product_id TEXT NOT NULL,name TEXT NOT NULL,quantity INTEGER NOT NULL,price REAL NOT NULL,unit TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS support_requests(id TEXT PRIMARY KEY,session_id TEXT NOT NULL,order_id TEXT NOT NULL,reason TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'requested',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS pending_actions(session_id TEXT PRIMARY KEY,kind TEXT NOT NULL,payload TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        """
        if USE_POSTGRES:
            for statement in schema.split(";"):
                if statement.strip(): c.execute(statement)
        else:
            c.executescript(schema)
        if c.execute("SELECT COUNT(*) AS count FROM products").fetchone()["count"] == 0:
            rows = [
                ("atta_aashirvaad","Whole Wheat Atta","Aashirvaad","Staples",285,"5 kg",40,"Whole wheat flour for everyday rotis","atta,aata,wheat flour,आटा"),
                ("atta_fortune","Chakki Fresh Atta","Fortune","Staples",260,"5 kg",32,"Chakki ground whole wheat flour","atta,aata,wheat flour,आटा"),
                ("atta_aashirvaad_1kg","Whole Wheat Atta","Aashirvaad","Staples",72,"1 kg",50,"Whole wheat flour for everyday rotis","atta,aata,wheat flour,आटा"),
                ("atta_fortune_1kg","Chakki Fresh Atta","Fortune","Staples",65,"1 kg",50,"Chakki ground whole wheat flour","atta,aata,wheat flour,आटा"),
                ("milk_amul","Taaza Toned Milk","Amul","Dairy",29,"500 ml",80,"Fresh toned milk","doodh,milk,दूध"),
                ("milk_mother","Toned Milk","Mother Dairy","Dairy",28,"500 ml",55,"Fresh toned milk","doodh,milk,दूध"),
                ("rice_tata","Tata Sampann Basmati Rice","Tata","Staples",189,"1 kg",30,"Premium basmati rice","chawal,rice,चावल"),
                ("salt_tata","Tata Salt","Tata","Staples",28,"1 kg",100,"Iodised vacuum evaporated salt","namak,salt,नमक"),
                ("oil_fortune","Sunflower Oil","Fortune","Cooking essentials",145,"1 L",45,"Refined sunflower cooking oil","tel,oil,तेल"),
                ("tea_tata","Tata Tea Gold","Tata","Beverages",155,"500 g",25,"Rich and aromatic tea","chai patti,tea,चाय पत्ती"),
            ]
            c.executemany("INSERT INTO products VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING", rows)


init_db()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str = Field(min_length=8, max_length=80)


class CartAdd(BaseModel):
    product_id: str
    quantity: int = Field(ge=1, le=99)


class CartUpdate(BaseModel):
    quantity: int = Field(ge=1, le=99)


class ConfirmRequest(BaseModel):
    session_id: str = Field(min_length=8, max_length=80)


class ReturnRequest(BaseModel):
    session_id: str = Field(min_length=8, max_length=80)
    reason: str = Field(min_length=3, max_length=300)


class EmptyToolArgs(BaseModel): pass
class SearchToolArgs(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    sort_by: Literal["relevance", "price"] = "relevance"
class ProductIDArgs(BaseModel): product_id: str = Field(min_length=1, max_length=80)
class CartItemArgs(ProductIDArgs): quantity: int = Field(ge=1, le=99)
class OrderIDArgs(BaseModel): order_id: str = Field(min_length=1, max_length=80)
class ReturnToolArgs(OrderIDArgs): reason: str = Field(min_length=3, max_length=300)


TOOL_VALIDATORS = {
    "search_products": SearchToolArgs,
    "get_product_details": ProductIDArgs,
    "add_to_cart": CartItemArgs,
    "update_cart_item": CartItemArgs,
    "remove_from_cart": ProductIDArgs,
    "track_order": OrderIDArgs,
    "cancel_order": OrderIDArgs,
    "request_return_or_refund": ReturnToolArgs,
    "get_cart": EmptyToolArgs,
    "get_orders": EmptyToolArgs,
    "place_order": EmptyToolArgs,
    "get_support": EmptyToolArgs,
}


def get_cart(session_id: str):
    with db() as c:
        rows = c.execute("SELECT ci.id,ci.product_id,ci.quantity,p.name,p.brand,p.price,p.unit,p.stock FROM cart_items ci JOIN products p ON p.id=ci.product_id WHERE ci.session_id=? ORDER BY p.name", (session_id,)).fetchall()
    items = [dict(r) | {"line_total": round(r["price"]*r["quantity"], 2)} for r in rows]
    return {"items": items, "total": round(sum(i["line_total"] for i in items), 2), "item_count": sum(i["quantity"] for i in items)}


def add_item(session_id: str, product_id: str, quantity: int):
    if not 1 <= quantity <= 99: raise HTTPException(422, "Quantity must be between 1 and 99")
    with db() as c:
        p = c.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if not p: raise HTTPException(404, "Product not found")
        existing = c.execute("SELECT quantity FROM cart_items WHERE session_id=? AND product_id=?", (session_id, product_id)).fetchone()
        new_quantity = quantity + (existing["quantity"] if existing else 0)
        if new_quantity > p["stock"]: raise HTTPException(409, f"Only {p['stock']} available")
        c.execute("INSERT INTO cart_items(id,session_id,product_id,quantity) VALUES(?,?,?,?) ON CONFLICT(session_id,product_id) DO UPDATE SET quantity=excluded.quantity", (str(uuid.uuid4()), session_id, product_id, new_quantity))
    return get_cart(session_id)


def place_order(session_id: str, require_confirmation: bool = False):
    with db() as c:
        if require_confirmation:
            confirmation=c.execute("SELECT session_id FROM pending_actions WHERE session_id=? AND kind='place_order'" + (" FOR UPDATE" if USE_POSTGRES else ""),(session_id,)).fetchone()
            if not confirmation: raise HTTPException(409,"No order confirmation is pending")
        items = c.execute("SELECT ci.product_id,ci.quantity,p.name,p.price,p.unit,p.stock FROM cart_items ci JOIN products p ON p.id=ci.product_id WHERE ci.session_id=?", (session_id,)).fetchall()
        if not items: raise HTTPException(400, "Your cart is empty")
        for item in items:
            if item["quantity"] > item["stock"]: raise HTTPException(409, f"Not enough stock for {item['name']}")
        order_id = "BS-" + uuid.uuid4().hex[:8].upper()
        total = round(sum(i["price"]*i["quantity"] for i in items), 2)
        c.execute("INSERT INTO orders(id,session_id,status,total) VALUES(?,?,?,?)", (order_id, session_id, "confirmed (demo)", total))
        c.executemany("INSERT INTO order_items(id,order_id,product_id,name,quantity,price,unit) VALUES(?,?,?,?,?,?,?)", [(str(uuid.uuid4()),order_id,i["product_id"],i["name"],i["quantity"],i["price"],i["unit"]) for i in items])
        for item in items:
            updated=c.execute("UPDATE products SET stock=stock-? WHERE id=? AND stock>=?",(item["quantity"],item["product_id"],item["quantity"]))
            if updated.rowcount != 1: raise HTTPException(409, f"Not enough stock for {item['name']}")
        c.execute("DELETE FROM cart_items WHERE session_id=?", (session_id,))
        if require_confirmation:c.execute("DELETE FROM pending_actions WHERE session_id=? AND kind='place_order'",(session_id,))
    return order_details(session_id, order_id)


def confirm_pending(session_id: str):
    with db() as c: pending=c.execute("SELECT * FROM pending_actions WHERE session_id=?",(session_id,)).fetchone()
    if not pending: return None
    payload=json.loads(pending["payload"])
    if pending["kind"] == "place_order":
        result=place_order(session_id,require_confirmation=True)
        return {"message":f"Demo order confirm ho gaya. Order ID {result['id']} hai. Koi real payment nahi li gayi.","language":"hi","actions":[{"type":"order_created"}],"data":result,"requires_confirmation":False,"provider":"demo-fallback"}
    if pending["kind"] == "cancel_order":
        order_id=payload["order_id"]
        with db() as c:
            order=c.execute("SELECT status FROM orders WHERE id=? AND session_id=?",(order_id,session_id)).fetchone()
            if not order or not order["status"].startswith("confirmed"):raise HTTPException(409,"This order can no longer be cancelled")
            items=c.execute("SELECT product_id,quantity FROM order_items WHERE order_id=?",(order_id,)).fetchall()
            for item in items:c.execute("UPDATE products SET stock=stock+? WHERE id=?",(item["quantity"],item["product_id"]))
            c.execute("UPDATE orders SET status='cancelled (demo)' WHERE id=?",(order_id,)); c.execute("DELETE FROM pending_actions WHERE session_id=?",(session_id,))
        return {"message":f"Demo order {order_id} cancel kar diya hai.","language":"hi","actions":[{"type":"order_cancelled"}],"data":order_details(session_id,order_id),"requires_confirmation":False,"provider":"demo-fallback"}
    if pending["kind"] == "return":
        rid=str(uuid.uuid4())
        with db() as c:c.execute("INSERT INTO support_requests(id,session_id,order_id,reason) VALUES(?,?,?,?)",(rid,session_id,payload["order_id"],payload["reason"])); c.execute("DELETE FROM pending_actions WHERE session_id=?",(session_id,))
        return {"message":f"Return request register ho gayi hai. Reference {rid[:8].upper()}. Yeh simulated request hai; refund process nahi hua.","language":"hi","actions":[{"type":"return_requested"}],"data":{"reference_id":rid},"requires_confirmation":False,"provider":"demo-fallback"}
    return None


def order_details(session_id: str, order_id: str):
    with db() as c:
        order = c.execute("SELECT * FROM orders WHERE id=? AND session_id=?", (order_id, session_id)).fetchone()
        if not order: raise HTTPException(404, "Order not found")
        items = c.execute("SELECT product_id,name,quantity,price,unit FROM order_items WHERE order_id=?", (order_id,)).fetchall()
    return dict(order) | {"items": [dict(x) for x in items]}


def normalized_search(q: str):
    q = q.strip().lower()
    with db() as c:
        rows = c.execute("SELECT * FROM products").fetchall()
    stop = {"mujhe","chahiye","dikhao","show","me","the","cheapest","cheap","lowest","sasta","wala","kaunsa","hai","price","add","kar","do","karo","please","ek","one","more","another","aur","kilo","kilogram","kg","ka","ki","ko","what","is","of","a","an","and","for","mein","mere","mera","cart","kya","sabse"}
    tokens = [x for x in re.findall(r"[\w\u0900-\u097f]+", q) if x not in stop]
    found=[]
    for row in rows:
        searchable = " ".join([row["name"],row["brand"],row["category"],row["aliases"],row["unit"]]).lower()
        if not tokens or all(t in searchable for t in tokens): found.append(dict(row))
    if any(w in q for w in ("sasta","cheapest","cheap","lowest")): found.sort(key=lambda x:x["price"])
    return found[:8]


def is_explicit_confirmation(message: str) -> bool:
    normalized=" ".join(re.findall(r"[a-zA-Z\u0900-\u097f]+",message.lower()))
    return normalized in {"yes","haan","ha","confirm","confirm karo","ji haan","haan confirm","yes confirm","हाँ","कर दो"}


def deterministic_reply(message: str, session_id: str):
    text = message.strip(); lower=text.lower()
    english=bool(re.search(r"\b(what|which|cheapest|show me|my|please|add|price|track|when|order status)\b",lower))
    pending = None
    with db() as c: pending=c.execute("SELECT * FROM pending_actions WHERE session_id=?",(session_id,)).fetchone()
    if pending and pending["kind"] == "return_reason":
        if is_explicit_confirmation(text):
            return {"message":"Return request bhejne se pehle mujhe reason chahiye. Jaise: item damaged tha ya galat item aaya.","language":"hi","actions":[],"data":{},"requires_confirmation":False,"provider":"demo-fallback"}
        payload=json.loads(pending["payload"]); details={"order_id":payload["order_id"],"reason":text}
        with db() as c:c.execute("UPDATE pending_actions SET kind='return',payload=? WHERE session_id=?",(json.dumps(details),session_id))
        return {"message":f"Samajh gaya: {text}. Yeh simulated return request hogi; koi actual refund nahi hoga. Kya confirm karte hain? Haan kahiye.","language":"hi","actions":[],"data":{"order_id":payload["order_id"]},"requires_confirmation":True,"provider":"demo-fallback"}
    if pending and is_explicit_confirmation(text):
        if pending["kind"] == "place_order":
            result=place_order(session_id,require_confirmation=True)
            return {"message":f"Demo order confirm ho gaya. Order ID {result['id']} hai. Koi real payment nahi li gayi.","language":"hi","actions":[{"type":"order_created"}],"data":result,"requires_confirmation":False,"provider":"demo-fallback"}
        if pending["kind"] == "cancel_order":
            order_id=json.loads(pending["payload"])["order_id"]
            with db() as c:c.execute("UPDATE orders SET status='cancelled (demo)' WHERE id=? AND session_id=?",(order_id,session_id)); c.execute("DELETE FROM pending_actions WHERE session_id=?",(session_id,))
            return {"message":f"Demo order {order_id} cancel kar diya hai.","language":"hi","actions":[{"type":"order_cancelled"}],"data":order_details(session_id,order_id),"requires_confirmation":False,"provider":"demo-fallback"}
        if pending["kind"] == "return":
            payload=json.loads(pending["payload"])
            rid=str(uuid.uuid4())
            with db() as c:c.execute("INSERT INTO support_requests(id,session_id,order_id,reason) VALUES(?,?,?,?)",(rid,session_id,payload["order_id"],payload["reason"])); c.execute("DELETE FROM pending_actions WHERE session_id=?",(session_id,))
            return {"message":f"Return request register ho gayi hai. Reference {rid[:8].upper()}. Yeh simulated request hai; refund process nahi hua.","language":"hi","actions":[{"type":"return_requested"}],"data":{"reference_id":rid},"requires_confirmation":False,"provider":"demo-fallback"}
    if re.search(r"\b(yes|haan|confirm)\b|हाँ", lower) and not pending:
        return {"message":"Abhi koi action confirmation pending nahi hai. Aap kya karna chahenge?","language":"hi","actions":[],"data":{},"requires_confirmation":False,"provider":"demo-fallback"}
    if any(x in lower for x in ["cart mein", "cart me", "my cart", "cart kya", "cart dikhao"]):
        cart=get_cart(session_id); names=", ".join(f"{i['quantity']} × {i['name']}" for i in cart["items"]) or "Cart khaali hai"
        message_out=f"Your basket has: {names}. Total ₹{cart['total']:.0f}." if english else f"Aapke cart mein: {names}. Total ₹{cart['total']:.0f}."
        return {"message":message_out,"language":"en" if english else "hi","actions":[],"data":cart,"requires_confirmation":False,"provider":"demo-fallback"}
    if any(x in lower for x in ["order cancel","cancel order","cancel kar","cancel my"]):
        with db() as c: order=c.execute("SELECT id FROM orders WHERE session_id=? AND status LIKE 'confirmed%' ORDER BY created_at DESC LIMIT 1",(session_id,)).fetchone()
        if not order:return {"message":"Aapka cancel karne layak koi demo order nahi mila.","language":"hi","actions":[],"data":{},"requires_confirmation":False,"provider":"demo-fallback"}
        with db() as c:c.execute("INSERT INTO pending_actions VALUES(?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(session_id) DO UPDATE SET kind=excluded.kind,payload=excluded.payload,created_at=CURRENT_TIMESTAMP",(session_id,"cancel_order",json.dumps({"order_id":order["id"]})))
        return {"message":f"Kya aap demo order {order['id']} cancel karna chahte hain? Confirm karne ke liye Haan kahiye.","language":"hi","actions":[],"data":{"order_id":order["id"]},"requires_confirmation":True,"provider":"demo-fallback"}
    if any(x in lower for x in ["order kab","track","my order","orders dikhao","order status","order dikhao"]):
        with db() as c: orders=c.execute("SELECT * FROM orders WHERE session_id=? ORDER BY created_at DESC",(session_id,)).fetchall()
        data=[dict(o) for o in orders]
        msg=(f"Aapka latest order {data[0]['id']} abhi {data[0]['status']} hai." if data else "Abhi aapka koi demo order nahi hai.")
        return {"message":msg,"language":"hi","actions":[],"data":{"orders":data},"requires_confirmation":False,"provider":"demo-fallback"}
    if any(x in lower for x in ["refund status","refund ka status","status of refund","mera refund"]):
        with db() as c: request=c.execute("SELECT id,status FROM support_requests WHERE session_id=? ORDER BY created_at DESC LIMIT 1",(session_id,)).fetchone()
        if not request:msg="Abhi koi return/refund request record nahi hui hai."
        else:msg=f"Request {request['id'][:8].upper()} ka status {request['status']} hai. Yeh simulated request hai; actual refund process nahi hua."
        return {"message":msg,"language":"en" if english else "hi","actions":[],"data":{"request":dict(request) if request else None,"actual_refund":False},"requires_confirmation":False,"provider":"demo-fallback"}
    if any(x in lower for x in ["refund","return","wapas"]):
        with db() as c: order=c.execute("SELECT id FROM orders WHERE session_id=? ORDER BY created_at DESC LIMIT 1",(session_id,)).fetchone()
        if not order:return {"message":"Return request ke liye pehle order zaroori hai.","language":"hi","actions":[],"data":{},"requires_confirmation":False,"provider":"demo-fallback"}
        has_reason=any(term in lower for term in ["because","damaged","wrong item","expired","poor quality","not fresh","galat","kharab","toota","expiry"])
        if not has_reason:
            with db() as c:c.execute("INSERT INTO pending_actions VALUES(?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(session_id) DO UPDATE SET kind=excluded.kind,payload=excluded.payload,created_at=CURRENT_TIMESTAMP",(session_id,"return_reason",json.dumps({"order_id":order["id"]})))
            return {"message":"Return request ke liye reason bataiye. Jaise: item damaged tha ya galat item aaya.","language":"hi","actions":[],"data":{"order_id":order["id"]},"requires_confirmation":False,"provider":"demo-fallback"}
        reason=text
        with db() as c:c.execute("INSERT INTO pending_actions VALUES(?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(session_id) DO UPDATE SET kind=excluded.kind,payload=excluded.payload,created_at=CURRENT_TIMESTAMP",(session_id,"return",json.dumps({"order_id":order["id"],"reason":reason})))
        return {"message":f"Main order {order['id']} ke liye simulated return request bhejunga. Refund nahi hoga. Kya confirm karte hain? Haan kahiye.","language":"hi","actions":[],"data":{"order_id":order["id"]},"requires_confirmation":True,"provider":"demo-fallback"}
    if any(x in lower for x in ["place order","checkout","order kar","mangwa","buy now"]):
        cart=get_cart(session_id)
        if not cart["items"]:return {"message":"Aapka cart khaali hai. Pehle koi product add karein.","language":"hi","actions":[],"data":cart,"requires_confirmation":False,"provider":"demo-fallback"}
        with db() as c:c.execute("INSERT INTO pending_actions VALUES(?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(session_id) DO UPDATE SET kind=excluded.kind,payload=excluded.payload,created_at=CURRENT_TIMESTAMP",(session_id,"place_order","{}"))
        return {"message":f"Aapke cart ka total ₹{cart['total']:.0f} hai. Yeh demo order hoga, payment nahi li jayegi. Kya order confirm karun? Haan kahiye.","language":"hi","actions":[],"data":cart,"requires_confirmation":True,"provider":"demo-fallback"}
    products=normalized_search(text)
    if any(x in lower for x in ["add","jod","daal","dal","chahiye","dikhao","show","cheapest","sasta","price","kitne"]):
        if not products:
            message_out="I couldn't find a matching product. Try another grocery name." if english else "Yeh product nahi mila. Koi aur naam bolkar dekhein."
            return {"message":message_out,"language":"en" if english else "hi","actions":[],"data":{"products":[]},"requires_confirmation":False,"provider":"demo-fallback"}
        if products and any(x in lower for x in ["add","jod","daal","dal","chahiye","add karo","add kar","more","another","aur"]):
            if re.search(r"\b(1|ek|one)\s*(kilo|kilogram|kg)\b", lower):
                one_kg=[p for p in products if p["unit"].lower() == "1 kg"]
                if one_kg: products=one_kg
            p=products[0]; qty= int(re.search(r"\b(\d+)\b",lower).group(1)) if re.search(r"\b(\d+)\b",lower) else 1
            cart=add_item(session_id,p["id"],qty)
            reply=f"{p['name']} added to your basket. New total: ₹{cart['total']:.0f}." if english else f"{p['name']} cart mein add kar diya. Ab total ₹{cart['total']:.0f} hai."
            return {"message":reply,"language":"en" if english else "hi","actions":[{"type":"cart_updated"}],"data":cart,"requires_confirmation":False,"provider":"demo-fallback"}
        listed="; ".join(f"{p['name']} ({p['brand']}) ₹{p['price']} / {p['unit']}" for p in products)
        reply=("Here are the matching products: " if english else "Yeh products mile: ")+listed
        return {"message":reply,"language":"en" if english else "hi","actions":[],"data":{"products":products},"requires_confirmation":False,"provider":"demo-fallback"}
    return {"message":"Namaste! Main grocery dhoondh sakta hoon, cart sambhal sakta hoon, aur demo orders track kar sakta hoon. Jaise: 'Mujhe aata chahiye' ya 'What is the price of Tata Salt?'","language":"hi","actions":[],"data":{},"requires_confirmation":False,"provider":"demo-fallback"}


FUNCTIONS = [
 {"name":"search_products","description":"Search or compare grocery products, optionally cheapest first","parameters":{"type":"object","properties":{"query":{"type":"string"},"sort_by":{"type":"string","enum":["relevance","price"]}},"required":["query"]}},
 {"name":"get_cart","description":"Show this session's current cart","parameters":{"type":"object","properties":{}}},
 {"name":"add_to_cart","description":"Add an available product using its exact product ID","parameters":{"type":"object","properties":{"product_id":{"type":"string"},"quantity":{"type":"integer"}},"required":["product_id","quantity"]}},
 {"name":"update_cart_item","description":"Set a cart item's quantity by product ID","parameters":{"type":"object","properties":{"product_id":{"type":"string"},"quantity":{"type":"integer"}},"required":["product_id","quantity"]}},
 {"name":"remove_from_cart","description":"Remove a product from the cart","parameters":{"type":"object","properties":{"product_id":{"type":"string"}},"required":["product_id"]}},
 {"name":"get_orders","description":"List this session's demo orders","parameters":{"type":"object","properties":{}}},
 {"name":"place_order","description":"Ask for explicit confirmation before a simulated demo order","parameters":{"type":"object","properties":{}}},
 {"name":"track_order","description":"Look up a demo order by ID","parameters":{"type":"object","properties":{"order_id":{"type":"string"}},"required":["order_id"]}},
 {"name":"cancel_order","description":"Ask explicit confirmation before cancelling an eligible demo order","parameters":{"type":"object","properties":{"order_id":{"type":"string"}},"required":["order_id"]}},
 {"name":"request_return_or_refund","description":"Ask confirmation before recording a simulated return request; never issue real refunds","parameters":{"type":"object","properties":{"order_id":{"type":"string"},"reason":{"type":"string"}},"required":["order_id","reason"]}},
 {"name":"get_support","description":"Explain order tracking, demo cancellation, and simulated return support","parameters":{"type":"object","properties":{}}},
 {"name":"get_product_details","description":"Get full catalogue details by product ID","parameters":{"type":"object","properties":{"product_id":{"type":"string"}},"required":["product_id"]}}
]


def execute_tool(name, args, sid):
    if name not in TOOL_VALIDATORS:raise HTTPException(400,"Unknown assistant tool")
    try:args=TOOL_VALIDATORS[name].model_validate(args).model_dump()
    except ValidationError as exc:raise HTTPException(422,"The assistant supplied invalid tool arguments") from exc
    if name == "search_products":
        results=normalized_search(args.get("query",""))
        if args.get("sort_by")=="price":results.sort(key=lambda p:p["price"])
        return {"products":results}
    if name == "get_product_details":
        with db() as c:r=c.execute("SELECT * FROM products WHERE id=?",(args["product_id"],)).fetchone()
        if not r:raise HTTPException(404,"Product not found")
        return dict(r)
    if name == "get_cart":return get_cart(sid)
    if name == "add_to_cart":return add_item(sid,args["product_id"],args["quantity"])
    if name in {"update_cart_item","remove_from_cart"}:
        with db() as c:
            row=c.execute("SELECT id FROM cart_items WHERE session_id=? AND product_id=?",(sid,args["product_id"])).fetchone()
            if not row:raise HTTPException(404,"Cart item not found")
            if name=="remove_from_cart":c.execute("DELETE FROM cart_items WHERE id=?",(row["id"],))
            else:
                p=c.execute("SELECT stock FROM products WHERE id=?",(args["product_id"],)).fetchone()
                if not 1 <= args["quantity"] <= 99 or args["quantity"]>p["stock"]:raise HTTPException(409,"Requested quantity is unavailable")
                c.execute("UPDATE cart_items SET quantity=? WHERE id=?",(args["quantity"],row["id"]))
        return get_cart(sid)
    if name == "get_orders":
        with db() as c:return {"orders":[dict(o) for o in c.execute("SELECT * FROM orders WHERE session_id=? ORDER BY created_at DESC",(sid,)).fetchall()]}
    if name == "track_order":return order_details(sid,args["order_id"])
    if name in {"place_order","cancel_order","request_return_or_refund"}:
        kind={"place_order":"place_order","cancel_order":"cancel_order","request_return_or_refund":"return"}[name]
        payload={} if kind=="place_order" else args
        if kind=="place_order" and not get_cart(sid)["items"]:raise HTTPException(400,"Your cart is empty")
        if kind in {"cancel_order","return"}:
            order=order_details(sid,args["order_id"])
            if kind=="cancel_order" and not order["status"].startswith("confirmed"):raise HTTPException(409,"This order cannot be cancelled")
        with db() as c:c.execute("INSERT INTO pending_actions VALUES(?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(session_id) DO UPDATE SET kind=excluded.kind,payload=excluded.payload,created_at=CURRENT_TIMESTAMP",(sid,kind,json.dumps(payload)))
        return {"confirmation_required":True,"action":kind,"details":payload}
    if name == "get_support":
        with db() as c: requests=[dict(r) for r in c.execute("SELECT id,order_id,reason,status,created_at FROM support_requests WHERE session_id=? ORDER BY created_at DESC",(sid,)).fetchall()]
        return {"message":"You can ask for order status, request cancellation for eligible demo orders, or request a simulated return. No actual payment or refund is processed.","requests":requests,"actual_refund":False}
    raise HTTPException(400,"Unknown assistant tool")


def gemini_reply(message: str, sid: str):
    from google import genai
    client=genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    tools=[{"type":"function", **function} for function in FUNCTIONS]
    system_instruction="You are BolSaathi, a kind, patient Indian shopping assistant. Understand and respond naturally in Hindi, English, and Hinglish, including code-switching. Keep answers short and clear. Use backend functions for catalogue and shopping facts. Never invent stock, price, order status or successful actions. place_order, cancel_order and return/refund tools only create a confirmation request; tell the user to explicitly confirm in a separate turn. These are demo operations, with no real payment or refund. Ask clarifying questions when needed."
    history=[{"type":"user_input","content":[{"type":"text","text":message}]}]
    requires_confirmation=False
    action_results=[]
    for _ in range(4):
        interaction=client.interactions.create(model=os.getenv("GEMINI_MODEL","gemini-3.8-flash"),system_instruction=system_instruction,store=False,input=history,tools=tools)
        results=[]
        for step in interaction.steps:
            history.append(step.model_dump())
            if step.type == "function_call":
                result=execute_tool(step.name,dict(step.arguments or {}),sid)
                if result.get("confirmation_required"):
                    requires_confirmation=True
                    action_results.append({"type":result.get("action")})
                elif step.name in {"add_to_cart","update_cart_item","remove_from_cart"}:
                    action_results.append({"type":"cart_updated"})
                results.append({"type":"function_result","name":step.name,"call_id":step.id,"result":[{"type":"text","text":json.dumps(result,ensure_ascii=False)}]})
        if not results:
            return {"message":interaction.output_text or "Main madad ke liye yahan hoon.","language":"auto","actions":action_results,"data":{},"requires_confirmation":requires_confirmation,"provider":"gemini"}
        history.extend(results)
    raise HTTPException(502,"Assistant reached its tool-call limit")


@app.get("/api/health")
def health(): return {"status":"ok","database":"sqlite","assistant":"gemini" if os.getenv("GEMINI_API_KEY") else "demo-fallback","voice":"wispr" if os.getenv("WISPR_API_KEY") else "unconfigured"}

@app.get("/api/products")
def products(q: str = "", sort: str = "relevance"):
    result=normalized_search(q)
    if sort=="price":result.sort(key=lambda p:p["price"])
    return {"products":result}

@app.get("/api/products/{product_id}")
def product_detail(product_id: str):
    with db() as c:r=c.execute("SELECT * FROM products WHERE id=?",(product_id,)).fetchone()
    if not r:raise HTTPException(404,"Product not found")
    return dict(r)

@app.get("/api/cart")
def cart(session_id: str): return get_cart(session_id)

@app.post("/api/cart/items")
def cart_add(payload: CartAdd, session_id: str): return add_item(session_id,payload.product_id,payload.quantity)

@app.patch("/api/cart/items/{product_id}")
def cart_update(product_id: str, payload: CartUpdate, session_id: str):
    with db() as c:
        p=c.execute("SELECT stock FROM products WHERE id=?",(product_id,)).fetchone()
        if not p:raise HTTPException(404,"Product not found")
        if payload.quantity>p["stock"]:raise HTTPException(409,"Not enough stock")
        c.execute("UPDATE cart_items SET quantity=? WHERE session_id=? AND product_id=?",(payload.quantity,session_id,product_id))
        if c.total_changes==0:raise HTTPException(404,"Cart item not found")
    return get_cart(session_id)

@app.delete("/api/cart/items/{product_id}")
def cart_remove(product_id: str, session_id: str):
    with db() as c:
        c.execute("DELETE FROM cart_items WHERE session_id=? AND product_id=?",(session_id,product_id))
        if c.total_changes==0:raise HTTPException(404,"Cart item not found")
    return get_cart(session_id)

@app.get("/api/orders")
def orders(session_id: str):
    with db() as c:return {"orders":[dict(o) for o in c.execute("SELECT * FROM orders WHERE session_id=? ORDER BY created_at DESC",(session_id,)).fetchall()]}

@app.post("/api/orders")
def create_order(payload: ConfirmRequest):
    return place_order(payload.session_id,require_confirmation=True)

@app.get("/api/orders/{order_id}")
def order_get(order_id: str, session_id: str):return order_details(session_id,order_id)

@app.post("/api/orders/{order_id}/cancel")
def order_cancel(order_id: str, payload: ConfirmRequest):
    with db() as c:
        p=c.execute("SELECT * FROM pending_actions WHERE session_id=? AND kind='cancel_order'",(payload.session_id,)).fetchone()
        if not p or json.loads(p["payload"]).get("order_id")!=order_id:raise HTTPException(409,"No matching cancellation confirmation is pending")
        order=c.execute("SELECT status FROM orders WHERE id=? AND session_id=?",(order_id,payload.session_id)).fetchone()
        if not order or not order["status"].startswith("confirmed"):raise HTTPException(409,"This order cannot be cancelled")
        items=c.execute("SELECT product_id,quantity FROM order_items WHERE order_id=?",(order_id,)).fetchall()
        for item in items:c.execute("UPDATE products SET stock=stock+? WHERE id=?",(item["quantity"],item["product_id"]))
        c.execute("UPDATE orders SET status='cancelled (demo)' WHERE id=?",(order_id,));c.execute("DELETE FROM pending_actions WHERE session_id=?",(payload.session_id,))
    return order_details(payload.session_id,order_id)

@app.post("/api/orders/{order_id}/return")
def return_request(order_id: str, payload: ReturnRequest):
    with db() as c:
        p=c.execute("SELECT * FROM pending_actions WHERE session_id=? AND kind='return'",(payload.session_id,)).fetchone()
        if not p:raise HTTPException(409,"No return confirmation is pending")
        data=json.loads(p["payload"])
        if data.get("order_id")!=order_id:raise HTTPException(409,"No matching return confirmation is pending")
        rid=str(uuid.uuid4());c.execute("INSERT INTO support_requests(id,session_id,order_id,reason) VALUES(?,?,?,?)",(rid,payload.session_id,order_id,payload.reason));c.execute("DELETE FROM pending_actions WHERE session_id=?",(payload.session_id,))
    return {"reference_id":rid,"status":"requested (simulated)","actual_refund":False}

@app.get("/api/support/requests")
def support_requests(session_id: str):
    with db() as c:return {"requests":[dict(r) for r in c.execute("SELECT * FROM support_requests WHERE session_id=? ORDER BY created_at DESC",(session_id,)).fetchall()]}

@app.post("/api/assistant/chat")
def assistant_chat(payload: ChatRequest):
    try:
        with db() as c: pending=c.execute("SELECT kind FROM pending_actions WHERE session_id=?",(payload.session_id,)).fetchone()
        if pending and pending["kind"] == "return_reason":
            return deterministic_reply(payload.message,payload.session_id)
        if is_explicit_confirmation(payload.message):
            confirmed=confirm_pending(payload.session_id)
            if confirmed:return confirmed
        if os.getenv("GEMINI_API_KEY"):
            return gemini_reply(payload.message,payload.session_id)
        return deterministic_reply(payload.message,payload.session_id)
    except HTTPException:raise
    except Exception as e:
        # Keep sensitive provider details out of the response; text fallback remains available.
        if os.getenv("GEMINI_API_KEY"):
            raise HTTPException(502,"The AI assistant is temporarily unavailable. Please try again or use the catalogue.") from e
        raise

@app.post("/api/transcribe")
async def transcribe(file: UploadFile = File(...), session_id: str = Form(...)):
    api_key=os.getenv("WISPR_API_KEY")
    if not api_key:raise HTTPException(503,"Voice transcription is not configured. You can type your request instead.")
    audio=await file.read((int(os.getenv("MAX_AUDIO_MB","12"))*1024*1024)+1)
    if not audio:raise HTTPException(400,"Audio recording was empty")
    if len(audio)>int(os.getenv("MAX_AUDIO_MB","12"))*1024*1024:raise HTTPException(413,"Recording is too large")
    if not audio.startswith(b"RIFF") or audio[8:12]!=b"WAVE":raise HTTPException(415,"Please provide WAV audio")
    try:
        with wave.open(BytesIO(audio),"rb") as wav:
            if wav.getnchannels()!=1 or wav.getframerate()!=16000 or wav.getsampwidth()!=2 or wav.getcomptype()!="NONE":
                raise HTTPException(415,"Audio must be mono, 16 kHz, 16-bit PCM WAV")
            if wav.getnframes()==0:raise HTTPException(400,"Audio recording was empty")
    except wave.Error as e:raise HTTPException(415,"The WAV recording could not be read") from e
    payload={"audio":base64.b64encode(audio).decode("ascii"),"language":["hi","en"],"context":{"app":{"name":"BolSaathi","type":"ai"},"dictionary_context":["atta","aata","doodh","chai patti","chawal","namak","tel","grocery","order","refund","return","Amul","Aashirvaad","Fortune","Tata"]}}
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response=await client.post(os.getenv("WISPR_API_URL","https://platform-api.wisprflow.ai/api/v1/dash/api"),headers={"Authorization":f"Bearer {api_key}","Content-Type":"application/json"},json=payload)
        response.raise_for_status();data=response.json()
        nested=data.get("result") if isinstance(data.get("result"),dict) else data.get("data") if isinstance(data.get("data"),dict) else {}
        text=data.get("text") or data.get("transcription") or data.get("transcript") or nested.get("text") or nested.get("transcription")
        if not text:raise HTTPException(502,"Transcription service returned no text")
        return {"text":text,"language":data.get("language",nested.get("language","auto"))}
    except HTTPException:raise
    except httpx.TimeoutException as e:raise HTTPException(504,"Transcription timed out. Please try again or type your request.") from e
    except httpx.HTTPStatusError as e:raise HTTPException(502,"Transcription service could not process the recording.") from e
    except Exception as e:raise HTTPException(502,"Transcription service is temporarily unavailable.") from e

