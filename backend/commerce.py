import json
import uuid
import math
from pathlib import Path
from datetime import datetime, timezone, timedelta

from fastapi import HTTPException
from .database import get_connection


DATA_DIR = Path(__file__).parent / "data"

RESTAURANTS = json.load(
    open(DATA_DIR / "restaurants.json", encoding="utf-8")
)

DISHES = json.load(
    open(DATA_DIR / "dishes.json", encoding="utf-8")
)

ORDER_STATUSES = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED"
]


# --------------------------------------------------
# DATABASE
# --------------------------------------------------

def initialize_commerce():
    conn = get_connection()

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS carts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            dish_id TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity > 0),
            UNIQUE(user_id, dish_id)
        );

        CREATE TABLE IF NOT EXISTS orders (
            id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            items TEXT NOT NULL,
            total REAL NOT NULL,
            status TEXT NOT NULL,
            address TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS confirmations (
            id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            cart_snapshot TEXT NOT NULL,
            total REAL NOT NULL,
            expires_at TEXT NOT NULL,
            used INTEGER DEFAULT 0
        );
    """)

    conn.commit()
    conn.close()


# --------------------------------------------------
# DATA HELPERS
# --------------------------------------------------

def get_restaurant(restaurant_id):
    return next(
        (r for r in RESTAURANTS if r["id"] == restaurant_id),
        None
    )


def get_dish(dish_id):
    return next(
        (d for d in DISHES if d["id"] == dish_id),
        None
    )


def get_user_coordinates(profile):
    lat = profile.get("lat", profile.get("latitude"))
    lng = profile.get("lng", profile.get("longitude"))

    if lat is None or lng is None:
        return None

    return float(lat), float(lng)


# --------------------------------------------------
# DISTANCE AND ETA
# --------------------------------------------------

def calculate_distance_km(lat1, lon1, lat2, lon2):
    radius = 6371

    lat1 = math.radians(float(lat1))
    lon1 = math.radians(float(lon1))
    lat2 = math.radians(float(lat2))
    lon2 = math.radians(float(lon2))

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return radius * 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )


def calculate_delivery_eta(restaurant, dish, profile):
    user_location = get_user_coordinates(profile)

    if user_location is None:
        # Fallback until the user's delivery coordinates are available.
        travel_minutes = 20
        distance_km = None
    else:
        distance_km = calculate_distance_km(
            restaurant["lat"],
            restaurant["lng"],
            user_location[0],
            user_location[1]
        )

        # Approximate urban delivery speed: 25 km/hour.
        travel_minutes = math.ceil(
            distance_km / 25 * 60
        )

    eta = dish["prep_minutes"] + travel_minutes

    return {
        "distance_km": round(distance_km, 2)
        if distance_km is not None else None,
        "travel_minutes": travel_minutes,
        "prep_minutes": dish["prep_minutes"],
        "estimated_delivery_minutes": eta
    }


# --------------------------------------------------
# DIET AND ALLERGY SAFETY
# --------------------------------------------------

def check_dish_safety(dish, profile):

    diet = profile.get("diet", "nonveg").lower()

    allergens = {
        str(item).strip().lower()
        for item in profile.get("allergens", [])
    }

    dish_type = dish.get("veg_type", "").lower()

    if diet == "veg" and dish_type != "veg":
        return False

    if diet == "jain":
        if dish_type != "veg":
            return False

        if not dish.get("jain_friendly", False):
            return False

    if diet == "eggetarian" and dish_type == "nonveg":
        return False

    dish_allergens = {
        str(item).strip().lower()
        for item in dish.get("allergens", [])
    }

    if allergens.intersection(dish_allergens):
        return False

    return True


# --------------------------------------------------
# RESTAURANT SEARCH
# --------------------------------------------------

def search_restaurants(profile, cuisine=None, min_rating=0):

    results = []

    for restaurant in RESTAURANTS:

        if restaurant["city"].lower() != profile["city"].lower():
            continue

        if not restaurant["is_open"]:
            continue

        if cuisine and cuisine.lower() not in restaurant["cuisine"].lower():
            continue

        if restaurant["rating"] < min_rating:
            continue

        safe_dishes = [
            dish for dish in DISHES
            if dish["restaurant_id"] == restaurant["id"]
            and check_dish_safety(dish, profile)
            and dish["price"] <= profile["budget"]
        ]

        if not safe_dishes:
            continue

        fastest_dish = min(
            safe_dishes,
            key=lambda d: d["prep_minutes"]
        )

        eta = calculate_delivery_eta(
            restaurant,
            fastest_dish,
            profile
        )

        results.append({
            **restaurant,
            "available_safe_dishes": len(safe_dishes),
            **eta
        })

    return sorted(
        results,
        key=lambda r: (-r["rating"], r["estimated_delivery_minutes"])
    )


# --------------------------------------------------
# MENU
# --------------------------------------------------

def get_menu(restaurant_id, profile):

    restaurant = get_restaurant(restaurant_id)

    if not restaurant:
        raise HTTPException(404, "Restaurant not found")

    menu = []

    for dish in DISHES:

        if dish["restaurant_id"] != restaurant_id:
            continue

        item = dict(dish)

        item["safe_for_profile"] = check_dish_safety(
            dish,
            profile
        )

        item["within_budget"] = (
            dish["price"] <= profile["budget"]
        )

        menu.append(item)

    return {
        "restaurant": restaurant,
        "menu": menu
    }


# --------------------------------------------------
# CART
# --------------------------------------------------

def add_to_cart(user_id, dish_id, quantity, profile):

    if quantity < 1 or quantity > 20:
        raise HTTPException(
            400,
            "Quantity must be between 1 and 20"
        )

    dish = get_dish(dish_id)

    if not dish:
        raise HTTPException(404, "Dish not found")

    restaurant = get_restaurant(dish["restaurant_id"])

    if not restaurant or not restaurant["is_open"]:
        raise HTTPException(400, "Restaurant is closed")

    if not check_dish_safety(dish, profile):
        raise HTTPException(
            400,
            "Dish violates dietary or allergy restrictions"
        )

    if dish["price"] > profile["budget"]:
        raise HTTPException(
            400,
            "Dish exceeds your individual budget"
        )

    conn = get_connection()

    try:
        conn.execute("""
            INSERT INTO carts (user_id, dish_id, quantity)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, dish_id)
            DO UPDATE SET quantity = quantity + excluded.quantity
        """, (user_id, dish_id, quantity))

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

    return view_cart(user_id, profile)


def view_cart(user_id, profile):

    conn = get_connection()

    try:
        rows = conn.execute(
            "SELECT dish_id, quantity FROM carts WHERE user_id=?",
            (user_id,)
        ).fetchall()

    finally:
        conn.close()

    items = []
    total = 0

    for row in rows:

        dish = get_dish(row["dish_id"])

        if not dish:
            continue

        restaurant = get_restaurant(dish["restaurant_id"])

        if not restaurant or not restaurant["is_open"]:
            continue

        if not check_dish_safety(dish, profile):
            continue

        quantity = row["quantity"]
        subtotal = round(dish["price"] * quantity, 2)

        total += subtotal

        items.append({
            "dish_id": dish["id"],
            "dish_name": dish["name"],
            "restaurant": restaurant["name"],
            "restaurant_id": restaurant["id"],
            "quantity": quantity,
            "unit_price": dish["price"],
            "subtotal": subtotal
        })

    return {
        "items": items,
        "total": round(total, 2),
        "budget": profile["budget"],
        "within_budget": total <= profile["budget"]
    }


# --------------------------------------------------
# ORDER PREVIEW
# --------------------------------------------------

def preview_order(user_id, profile):

    cart = view_cart(user_id, profile)

    if not cart["items"]:
        raise HTTPException(400, "Your cart is empty")

    if not cart["within_budget"]:
        raise HTTPException(
            400,
            f"Cart total ₹{cart['total']} exceeds your budget "
            f"of ₹{profile['budget']}"
        )

    if cart["total"] > 2000:
        raise HTTPException(
            400,
            "Order exceeds ₹2,000. Additional explicit confirmation required."
        )

    snapshot = json.dumps(
        cart["items"],
        sort_keys=True
    )

    confirmation_id = str(uuid.uuid4())

    expires_at = (
        datetime.now(timezone.utc)
        + timedelta(minutes=10)
    ).isoformat()

    conn = get_connection()

    try:
        conn.execute("""
            INSERT INTO confirmations
            (id, user_id, cart_snapshot, total, expires_at, used)
            VALUES (?, ?, ?, ?, ?, 0)
        """, (
            confirmation_id,
            user_id,
            snapshot,
            cart["total"],
            expires_at
        ))

        conn.commit()

    finally:
        conn.close()

    return {
        "confirmation_id": confirmation_id,
        "items": cart["items"],
        "total": cart["total"],
        "expires_at": expires_at,
        "message": "Review your order and explicitly confirm before placing it."
    }


# --------------------------------------------------
# PLACE ORDER
# --------------------------------------------------

def place_order(user_id, confirmation_id, profile):

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        confirmation = conn.execute("""
            SELECT * FROM confirmations
            WHERE id=? AND user_id=?
        """, (confirmation_id, user_id)).fetchone()

        if not confirmation:
            raise HTTPException(400, "Invalid confirmation ID")

        if confirmation["used"]:
            raise HTTPException(400, "Confirmation already used")

        expiry = datetime.fromisoformat(
            confirmation["expires_at"]
        )

        if datetime.now(timezone.utc) >= expiry:
            raise HTTPException(400, "Confirmation expired")

        rows = conn.execute("""
            SELECT dish_id, quantity
            FROM carts WHERE user_id=?
        """, (user_id,)).fetchall()

        current_items = []

        for row in rows:

            dish = get_dish(row["dish_id"])

            if not dish:
                raise HTTPException(400, "Cart contains invalid dish")

            restaurant = get_restaurant(dish["restaurant_id"])

            if not restaurant or not restaurant["is_open"]:
                raise HTTPException(400, "Restaurant is closed")

            if not check_dish_safety(dish, profile):
                raise HTTPException(
                    400,
                    "Cart violates dietary or allergy restrictions"
                )

            current_items.append({
                "dish_id": dish["id"],
                "dish_name": dish["name"],
                "restaurant": restaurant["name"],
                "restaurant_id": restaurant["id"],
                "quantity": row["quantity"],
                "unit_price": dish["price"],
                "subtotal": round(
                    dish["price"] * row["quantity"], 2
                )
            })

        current_items.sort(key=lambda x: x["dish_id"])

        snapshot_items = json.loads(
            confirmation["cart_snapshot"]
        )

        snapshot_items.sort(key=lambda x: x["dish_id"])

        if current_items != snapshot_items:
            raise HTTPException(
                400,
                "Cart changed after preview. Generate a new preview."
            )

        total = round(
            sum(item["subtotal"] for item in current_items),
            2
        )

        if total > profile["budget"]:
            raise HTTPException(400, "Order exceeds your budget")

        if total != confirmation["total"]:
            raise HTTPException(400, "Order total changed")

        order_id = str(uuid.uuid4())

        now = datetime.now(timezone.utc).isoformat()

        conn.execute("""
            INSERT INTO orders
            (id, user_id, items, total, status, address, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            order_id,
            user_id,
            json.dumps(current_items),
            total,
            "PLACED",
            profile.get("address"),
            now
        ))

        conn.execute(
            "UPDATE confirmations SET used=1 WHERE id=?",
            (confirmation_id,)
        )

        conn.execute(
            "DELETE FROM carts WHERE user_id=?",
            (user_id,)
        )

        conn.commit()

        return {
            "order_id": order_id,
            "status": "PLACED",
            "total": total,
            "created_at": now
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# --------------------------------------------------
# ORDER TRACKING
# --------------------------------------------------

def track_order(user_id, order_id):

    conn = get_connection()

    try:
        order = conn.execute(
            "SELECT * FROM orders WHERE id=? AND user_id=?",
            (order_id, user_id)
        ).fetchone()

    finally:
        conn.close()

    if not order:
        raise HTTPException(404, "Order not found")

    result = dict(order)
    result["items"] = json.loads(result["items"])

    return result


# --------------------------------------------------
# ORDER STATUS SIMULATOR
# --------------------------------------------------

def advance_order_status(user_id, order_id):

    conn = get_connection()

    try:
        order = conn.execute("""
            SELECT status FROM orders
            WHERE id=? AND user_id=?
        """, (order_id, user_id)).fetchone()

        if not order:
            raise HTTPException(404, "Order not found")

        current_status = order["status"]

        if current_status == "CANCELLED":
            raise HTTPException(400, "Order was cancelled")

        if current_status == "DELIVERED":
            return {
                "order_id": order_id,
                "status": "DELIVERED"
            }

        index = ORDER_STATUSES.index(current_status)

        next_status = ORDER_STATUSES[index + 1]

        conn.execute(
            "UPDATE orders SET status=? WHERE id=? AND user_id=?",
            (next_status, order_id, user_id)
        )

        conn.commit()

        return {
            "order_id": order_id,
            "status": next_status
        }

    finally:
        conn.close()


# --------------------------------------------------
# CANCEL ORDER
# --------------------------------------------------

def cancel_order(user_id, order_id):

    conn = get_connection()

    try:
        order = conn.execute("""
            SELECT status FROM orders
            WHERE id=? AND user_id=?
        """, (order_id, user_id)).fetchone()

        if not order:
            raise HTTPException(404, "Order not found")

        if order["status"] not in ["PLACED", "ACCEPTED"]:
            raise HTTPException(
                400,
                "This order can no longer be cancelled"
            )

        conn.execute("""
            UPDATE orders SET status='CANCELLED'
            WHERE id=? AND user_id=?
        """, (order_id, user_id))

        conn.commit()

        return {
            "order_id": order_id,
            "status": "CANCELLED"
        }

    finally:
        conn.close()