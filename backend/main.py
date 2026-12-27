import asyncio
import json
import secrets
import uuid

from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query, Depends
from pydantic import BaseModel, Field

# DATABASE
from backend.database import initialize_database, get_connection

# AUTHENTICATION
from backend.auth import (
    hash_password,
    create_token,
    get_current_user
)

# COMMERCE ENGINE
from backend.commerce import (
    initialize_commerce,
    search_restaurants as commerce_search,
    get_menu as commerce_menu,
    add_to_cart,
    view_cart,
    preview_order,
    place_order,
    track_order,
    cancel_order,
    advance_order_status
)

# MCP SERVER
from backend.mcp_server import mcp, mcp_app


# ==================================================
# ORDER STATUS SIMULATOR
# ==================================================

async def order_status_simulator():
    while True:
        conn = get_connection()

        try:
            orders = conn.execute("""
                SELECT id, user_id
                FROM orders
                WHERE status IN (
                    'PLACED',
                    'ACCEPTED',
                    'PREPARING',
                    'OUT_FOR_DELIVERY'
                )
            """).fetchall()

        finally:
            conn.close()

        for order in orders:
            try:
                advance_order_status(
                    order["user_id"],
                    order["id"]
                )

            except Exception as error:
                print(
                    f"Order simulator error for "
                    f"{order['id']}: {error}"
                )

        await asyncio.sleep(30)


# ==================================================
# APPLICATION LIFESPAN
# ==================================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    simulator_task = asyncio.create_task(
        order_status_simulator()
    )

    try:
        async with mcp.session_manager.run():
            yield

    finally:
        simulator_task.cancel()

        try:
            await simulator_task

        except asyncio.CancelledError:
            pass


# ==================================================
# APPLICATION INITIALIZATION
# ==================================================

app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering platform",
    version="1.0.0",
    lifespan=lifespan
)

initialize_database()
initialize_commerce()

DATA_DIR = Path(__file__).parent / "data"


# ==================================================
# LOAD DATASETS
# ==================================================

def load_json(filename):
    file_path = DATA_DIR / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


restaurants = load_json("restaurants.json")
dishes = load_json("dishes.json")
intents = load_json("intents.json")


# ==================================================
# REQUEST MODELS
# ==================================================

VALID_DIETS = {
    "veg",
    "jain",
    "eggetarian",
    "nonveg"
}


class EvalTokenRequest(BaseModel):
    diet: str
    allergens: List[str] = Field(default_factory=list)
    city: str
    budget: float = Field(gt=0)


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str = Field(min_length=8)
    diet: str
    allergens: List[str] = Field(default_factory=list)
    city: str
    budget: float = Field(gt=0)
    address: Optional[str] = None


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdateRequest(BaseModel):
    diet: str
    allergens: List[str] = Field(default_factory=list)
    city: str
    budget: float = Field(gt=0)
    address: Optional[str] = None


class CartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(ge=1, le=20)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str


class CancelOrderRequest(BaseModel):
    order_id: str


# ==================================================
# VALIDATION
# ==================================================

def validate_diet(diet):
    if diet not in VALID_DIETS:
        raise HTTPException(
            status_code=400,
            detail="Diet must be veg, jain, eggetarian or nonveg"
        )


# ==================================================
# HOME AND HEALTH
# ==================================================

@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie API",
        "status": "running",
        "project": "Twiggy Genie"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "restaurants_loaded": len(restaurants),
        "dishes_loaded": len(dishes),
        "intents_loaded": len(intents)
    }


# ==================================================
# PUBLIC RESTAURANT SEARCH
# ==================================================

@app.get("/restaurants")
def public_search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    min_rating: float = Query(default=0, ge=0, le=5)
):
    results = restaurants

    if city:
        results = [
            r for r in results
            if r["city"].lower() == city.lower()
        ]

    if cuisine:
        results = [
            r for r in results
            if cuisine.lower() in r["cuisine"].lower()
        ]

    results = [
        r for r in results
        if float(r["rating"]) >= min_rating
    ]

    return {
        "count": len(results),
        "restaurants": results
    }


# ==================================================
# PUBLIC RESTAURANT DETAILS
# ==================================================

@app.get("/restaurants/{restaurant_id}")
def public_get_restaurant(restaurant_id: str):

    for restaurant in restaurants:
        if restaurant["id"] == restaurant_id:
            return restaurant

    raise HTTPException(
        status_code=404,
        detail="Restaurant not found"
    )


# ==================================================
# PUBLIC MENU
# ==================================================

@app.get("/restaurants/{restaurant_id}/menu")
def public_get_menu(restaurant_id: str):

    restaurant_exists = any(
        r["id"] == restaurant_id
        for r in restaurants
    )

    if not restaurant_exists:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    menu = [
        dish for dish in dishes
        if dish["restaurant_id"] == restaurant_id
    ]

    return {
        "restaurant_id": restaurant_id,
        "total_dishes": len(menu),
        "menu": menu
    }


# ==================================================
# EVALUATION TOKEN
# ==================================================

@app.post("/api/eval/token")
def create_evaluation_token(request: EvalTokenRequest):

    validate_diet(request.diet)

    if not request.city.strip():
        raise HTTPException(
            status_code=400,
            detail="City cannot be empty"
        )

    unique_id = uuid.uuid4().hex

    email = f"eval_{unique_id}@twiggy.local"
    name = "Evaluation User"
    password = secrets.token_urlsafe(32)

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO users (name, email, password_hash)
            VALUES (?, ?, ?)
            """,
            (name, email, hash_password(password))
        )

        user_id = cursor.lastrowid

        cursor.execute(
            """
            INSERT INTO profiles
            (user_id, diet, allergens, city, budget)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                user_id,
                request.diet,
                json.dumps(request.allergens),
                request.city.strip(),
                request.budget
            )
        )

        conn.commit()

    except Exception:
        conn.rollback()

        raise HTTPException(
            status_code=500,
            detail="Could not create evaluation user"
        )

    finally:
        conn.close()

    token = create_token(user_id)

    return {"token": token}


# ==================================================
# USER REGISTRATION
# ==================================================

@app.post("/api/auth/register")
def register_user(request: RegisterRequest):

    validate_diet(request.diet)

    if not request.name.strip() or not request.email.strip():
        raise HTTPException(
            status_code=400,
            detail="Name and email are required"
        )

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO users (name, email, password_hash)
            VALUES (?, ?, ?)
            """,
            (
                request.name.strip(),
                request.email.strip().lower(),
                hash_password(request.password)
            )
        )

        user_id = cursor.lastrowid

        cursor.execute(
            """
            INSERT INTO profiles
            (user_id, diet, allergens, city, budget, address)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                request.diet,
                json.dumps(request.allergens),
                request.city,
                request.budget,
                request.address
            )
        )

        conn.commit()

    except Exception:
        conn.rollback()

        raise HTTPException(
            status_code=409,
            detail="Email already registered or invalid registration"
        )

    finally:
        conn.close()

    token = create_token(user_id)

    return {
        "message": "Registration successful",
        "token": token
    }


# ==================================================
# USER LOGIN
# ==================================================

@app.post("/api/auth/login")
def login_user(request: LoginRequest):

    conn = get_connection()

    try:
        user = conn.execute(
            """
            SELECT id, password_hash
            FROM users
            WHERE email = ?
            """,
            (request.email.strip().lower(),)
        ).fetchone()

    finally:
        conn.close()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    if user["password_hash"] != hash_password(request.password):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    token = create_token(user["id"])

    return {
        "message": "Login successful",
        "token": token
    }


# ==================================================
# GET USER PROFILE
# ==================================================

@app.get("/api/profile")
def get_profile(user=Depends(get_current_user)):

    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "diet": user["diet"],
        "allergens": user["allergens"],
        "city": user["city"],
        "budget": user["budget"],
        "address": user["address"]
    }


# ==================================================
# UPDATE USER PROFILE
# ==================================================

@app.put("/api/profile")
def update_profile(
    request: ProfileUpdateRequest,
    user=Depends(get_current_user)
):

    validate_diet(request.diet)

    if not request.city.strip():
        raise HTTPException(
            status_code=400,
            detail="City cannot be empty"
        )

    conn = get_connection()

    try:
        conn.execute(
            """
            UPDATE profiles
            SET diet = ?,
                allergens = ?,
                city = ?,
                budget = ?,
                address = ?
            WHERE user_id = ?
            """,
            (
                request.diet,
                json.dumps(request.allergens),
                request.city.strip(),
                request.budget,
                request.address,
                user["id"]
            )
        )

        conn.commit()

    finally:
        conn.close()

    return {"message": "Profile updated successfully"}


# ==================================================
# AUTHENTICATED RESTAURANT SEARCH
# ==================================================

@app.get("/api/restaurants")
def api_search_restaurants(
    cuisine: Optional[str] = None,
    min_rating: float = Query(default=0, ge=0, le=5),
    user=Depends(get_current_user)
):

    return commerce_search(
        user,
        cuisine,
        min_rating
    )


# ==================================================
# AUTHENTICATED MENU
# ==================================================

@app.get("/api/restaurants/{restaurant_id}/menu")
def api_get_menu(
    restaurant_id: str,
    user=Depends(get_current_user)
):

    return commerce_menu(
        restaurant_id,
        user
    )


# ==================================================
# ADD TO CART
# ==================================================

@app.post("/api/cart/add")
def api_add_to_cart(
    request: CartRequest,
    user=Depends(get_current_user)
):

    return add_to_cart(
        user["id"],
        request.dish_id,
        request.quantity,
        user
    )


# ==================================================
# VIEW CART
# ==================================================

@app.get("/api/cart")
def api_view_cart(user=Depends(get_current_user)):

    return view_cart(
        user["id"],
        user
    )


# ==================================================
# PREVIEW ORDER
# ==================================================

@app.post("/api/orders/preview")
def api_preview_order(user=Depends(get_current_user)):

    return preview_order(
        user["id"],
        user
    )


# ==================================================
# PLACE ORDER
# ==================================================

@app.post("/api/orders/place")
def api_place_order(
    request: PlaceOrderRequest,
    user=Depends(get_current_user)
):

    return place_order(
        user["id"],
        request.confirmation_id,
        user
    )


# ==================================================
# TRACK ORDER
# ==================================================

@app.get("/api/orders/{order_id}")
def api_track_order(
    order_id: str,
    user=Depends(get_current_user)
):

    return track_order(
        user["id"],
        order_id
    )


# ==================================================
# CANCEL ORDER
# ==================================================

@app.post("/api/orders/cancel")
def api_cancel_order(
    request: CancelOrderRequest,
    user=Depends(get_current_user)
):

    return cancel_order(
        user["id"],
        request.order_id
    )


# ==================================================
# MCP SERVER MOUNT
# ==================================================

app.mount("/mcp", mcp_app)