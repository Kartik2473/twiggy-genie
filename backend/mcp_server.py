import json
from contextvars import ContextVar

from fastapi.security import HTTPAuthorizationCredentials
from mcp.server.mcpserver import MCPServer

from backend.auth import get_current_user

from backend.commerce import (
    search_restaurants as commerce_search,
    get_menu as commerce_menu,
    add_to_cart as commerce_add,
    view_cart as commerce_view_cart,
    preview_order as commerce_preview,
    place_order as commerce_place,
    track_order as commerce_track,
    cancel_order as commerce_cancel
)


# ==================================================
# USER CONTEXT
# ==================================================

current_user = ContextVar("current_user", default=None)


def get_user():
    user = current_user.get()

    if user is None:
        raise ValueError("Authentication required")

    return user


# ==================================================
# MCP SERVER — SDK V2
# ==================================================

mcp = MCPServer(
    name="Twiggy Genie",
    instructions=(
        "AI food ordering assistant. Respect dietary restrictions, "
        "allergens, budget and explicit order confirmation. "
        "Never place an order without a valid preview confirmation ID."
    ),
    version="1.0.0"
)


# ==================================================
# TOOL 1: SEARCH RESTAURANTS
# ==================================================

@mcp.tool()
def search_restaurants(
    cuisine: str = "",
    min_rating: float = 0
) -> dict:
    """Search restaurants matching the user's city and food preferences."""

    user = get_user()

    return commerce_search(
        user,
        cuisine or None,
        min_rating
    )


# ==================================================
# TOOL 2: GET MENU
# ==================================================

@mcp.tool()
def get_menu(restaurant_id: str) -> dict:
    """Get restaurant menu with dietary and allergen safety information."""

    user = get_user()

    return commerce_menu(restaurant_id, user)


# ==================================================
# TOOL 3: ADD TO CART
# ==================================================

@mcp.tool()
def add_to_cart(
    dish_id: str,
    quantity: int = 1
) -> dict:
    """Add a safe dish to the authenticated user's cart."""

    user = get_user()

    if quantity < 1 or quantity > 20:
        raise ValueError("Quantity must be between 1 and 20")

    return commerce_add(
        user["id"],
        dish_id,
        quantity,
        user
    )


# ==================================================
# TOOL 4: VIEW CART
# ==================================================

@mcp.tool()
def view_cart() -> dict:
    """View the authenticated user's cart and total."""

    user = get_user()

    return commerce_view_cart(user["id"], user)


# ==================================================
# TOOL 5: PREVIEW ORDER
# ==================================================

@mcp.tool()
def preview_order() -> dict:
    """Preview the cart and generate a temporary confirmation ID."""

    user = get_user()

    return commerce_preview(user["id"], user)


# ==================================================
# TOOL 6: PLACE ORDER
# ==================================================

@mcp.tool()
def place_order(confirmation_id: str) -> dict:
    """Place an order using a valid, unexpired preview confirmation ID."""

    user = get_user()

    if not confirmation_id:
        raise ValueError("Confirmation ID is required")

    return commerce_place(
        user["id"],
        confirmation_id,
        user
    )


# ==================================================
# TOOL 7: TRACK ORDER
# ==================================================

@mcp.tool()
def track_order(order_id: str) -> dict:
    """Track an order belonging to the authenticated user."""

    user = get_user()

    return commerce_track(user["id"], order_id)


# ==================================================
# TOOL 8: CANCEL ORDER
# ==================================================

@mcp.tool()
def cancel_order(order_id: str) -> dict:
    """Cancel an eligible order belonging to the authenticated user."""

    user = get_user()

    return commerce_cancel(user["id"], order_id)


# ==================================================
# BEARER TOKEN AUTHENTICATION MIDDLEWARE
# ==================================================

class MCPAuthMiddleware:

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))

        authorization = headers.get(
            b"authorization", b""
        ).decode("utf-8")

        if not authorization.startswith("Bearer "):
            await self.unauthorized(send)
            return

        token = authorization[7:].strip()

        if not token:
            await self.unauthorized(send)
            return

        try:
            credentials = HTTPAuthorizationCredentials(
                scheme="Bearer",
                credentials=token
            )

            user = get_current_user(credentials)

        except Exception:
            await self.unauthorized(send)
            return

        context_token = current_user.set(user)

        try:
            await self.app(scope, receive, send)
        finally:
            current_user.reset(context_token)

    async def unauthorized(self, send):

        body = json.dumps({
            "error": "Unauthorized",
            "message": "A valid bearer token is required."
        }).encode("utf-8")

        await send({
            "type": "http.response.start",
            "status": 401,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode())
            ]
        })

        await send({
            "type": "http.response.body",
            "body": body
        })


# ==================================================
# STREAMABLE HTTP MCP APPLICATION
# ==================================================

mcp_http_app = mcp.streamable_http_app(
    streamable_http_path="/"
)

mcp_app = MCPAuthMiddleware(mcp_http_app)