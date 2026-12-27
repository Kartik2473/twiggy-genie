import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import requests
import streamlit as st

from backend.agent import run_agent


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

API_URL = os.getenv(
    "API_URL",
    "https://twiggy-genie-ta23.onrender.com"
).rstrip("/")

st.set_page_config(
    page_title="Twiggy Genie",
    page_icon="🍔",
    layout="wide"
)


# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

DEFAULT_STATE = {
    "token": None,
    "user": None,
    "messages": [],
    "agent_history": [],
    "cart": None,
    "preview": None,
    "last_order": None,
    "restaurants": [],
    "selected_restaurant": None,
}

for key, value in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = value


# --------------------------------------------------
# API HELPERS
# --------------------------------------------------

def api_request(method, endpoint, data=None, params=None):

    headers = {}

    if st.session_state.token:
        headers["Authorization"] = (
            f"Bearer {st.session_state.token}"
        )

    try:
        response = requests.request(
            method=method,
            url=f"{API_URL}{endpoint}",
            json=data,
            params=params,
            headers=headers,
            timeout=30
        )

        try:
            result = response.json()
        except ValueError:
            result = {"detail": response.text}

        if response.status_code >= 400:
            return False, result

        return True, result

    except requests.exceptions.ConnectionError:
        return False, {
            "detail": "Unable to connect to the backend. Please try again."
        }

    except requests.exceptions.Timeout:
        return False, {
            "detail": "The backend request timed out. Please try again."
        }

    except requests.exceptions.RequestException as error:
        return False, {"detail": str(error)}


def show_error(result):

    if isinstance(result, dict):
        message = (
            result.get("detail")
            or result.get("message")
            or str(result)
        )
    else:
        message = str(result)

    st.error(message)


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

def login():

    st.title("🍔 Twiggy Genie")
    st.caption("Your AI-powered food ordering assistant")

    login_tab, register_tab = st.tabs(
        ["Login", "Create Account"]
    )

    with login_tab:

        st.subheader("Welcome back")

        email = st.text_input(
            "Email",
            key="login_email"
        )

        password = st.text_input(
            "Password",
            type="password",
            key="login_password"
        )

        if st.button(
            "Login",
            use_container_width=True
        ):

            if not email or not password:
                st.warning("Enter your email and password.")

            else:

                success, result = api_request(
                    "POST",
                    "/api/auth/login",
                    {
                        "email": email,
                        "password": password
                    }
                )

                if success:

                    st.session_state.token = result.get("token")
                    st.session_state.user = result

                    st.rerun()

                else:
                    show_error(result)

    with register_tab:

        st.subheader("Create your account")

        name = st.text_input(
            "Full Name",
            key="register_name"
        )

        email = st.text_input(
            "Email Address",
            key="register_email"
        )

        password = st.text_input(
            "Create Password",
            type="password",
            key="register_password"
        )

        city = st.text_input(
            "City",
            value="Pune",
            key="register_city"
        )

        address = st.text_input(
            "Delivery Address",
            key="register_address"
        )

        diet = st.selectbox(
            "Dietary Preference",
            ["veg", "nonveg", "jain", "eggetarian"],
            key="register_diet"
        )

        allergens = st.multiselect(
            "Allergies",
            [
                "peanuts",
                "milk",
                "soy",
                "gluten",
                "eggs",
                "nuts",
                "shellfish"
            ],
            key="register_allergens"
        )

        budget = st.number_input(
            "Default Budget (₹)",
            min_value=100,
            max_value=10000,
            value=500,
            key="register_budget"
        )

        if st.button(
            "Create Account",
            use_container_width=True
        ):

            if not name or not email or not password:

                st.warning(
                    "Complete all required fields."
                )

            elif len(password) < 8:

                st.warning(
                    "Password must contain at least 8 characters."
                )

            else:

                success, result = api_request(
                    "POST",
                    "/api/auth/register",
                    {
                        "name": name,
                        "email": email,
                        "password": password,
                        "diet": diet,
                        "allergens": allergens,
                        "city": city,
                        "budget": budget,
                        "address": address
                    }
                )

                if success:

                    st.session_state.token = result.get("token")
                    st.session_state.user = result

                    st.success(
                        "Account created successfully!"
                    )

                    st.rerun()

                else:
                    show_error(result)


# --------------------------------------------------
# LOGOUT
# --------------------------------------------------

def logout():

    for key, value in DEFAULT_STATE.items():
        st.session_state[key] = value

    st.rerun()


# --------------------------------------------------
# SIDEBAR
# --------------------------------------------------

def sidebar():

    st.sidebar.title("🍔 Twiggy Genie")

    st.sidebar.caption(
        "AI Food Ordering Assistant"
    )

    st.sidebar.success(
        "You are logged in."
    )

    if st.sidebar.button(
        "Logout",
        use_container_width=True
    ):
        logout()

    st.sidebar.divider()

    st.sidebar.markdown(
        "### Your Preferences"
    )

    if st.sidebar.button(
        "Refresh Profile"
    ):
        st.rerun()

    success, profile = api_request(
        "GET",
        "/api/profile"
    )

    if success and isinstance(profile, dict):

        st.sidebar.write(
            "**Diet:**",
            profile.get("diet", "Not available")
        )

        st.sidebar.write(
            "**City:**",
            profile.get("city", "Not available")
        )

        st.sidebar.write(
            "**Budget:**",
            f"₹{profile.get('budget', 'Not available')}"
        )

        st.sidebar.write(
            "**Allergens:**",
            ", ".join(profile.get("allergens", []))
        )


# --------------------------------------------------
# RESTAURANT SEARCH
# --------------------------------------------------

def restaurant_page():

    st.header("🔍 Find Restaurants")

    col1, col2 = st.columns(2)

    with col1:

        cuisine = st.selectbox(
            "Cuisine",
            [
                "All",
                "Indian",
                "Chinese",
                "Italian",
                "South Indian",
                "North Indian",
                "Fast Food",
                "Continental"
            ]
        )

    with col2:

        min_rating = st.slider(
            "Minimum Rating",
            0.0,
            5.0,
            3.0,
            0.5
        )

    if st.button("Search Restaurants"):

        params = {
            "min_rating": min_rating
        }

        if cuisine != "All":
            params["cuisine"] = cuisine

        success, result = api_request(
            "GET",
            "/api/restaurants",
            params=params
        )

        if success:

            restaurants = result

            if isinstance(result, dict):

                restaurants = result.get(
                    "restaurants",
                    result.get("results", [])
                )

            st.session_state.restaurants = restaurants

            st.session_state.selected_restaurant = None

        else:
            show_error(result)

    restaurants = st.session_state.restaurants

    if restaurants:

        for restaurant in restaurants:

            with st.container(border=True):

                col1, col2 = st.columns([3, 1])

                with col1:

                    st.subheader(
                        restaurant.get(
                            "name",
                            "Restaurant"
                        )
                    )

                    st.write(
                        restaurant.get(
                            "cuisine",
                            "Cuisine unavailable"
                        )
                    )

                    st.write(
                        f"⭐ {restaurant.get('rating', 'N/A')}"
                    )

                    st.write(
                        restaurant.get("description", "")
                    )

                with col2:

                    st.write(
                        f"Price band: {restaurant.get('price_band', 'N/A')}"
                    )

                    restaurant_id = restaurant.get("id")

                    if st.button(
                        "View Menu",
                        key=f"menu_{restaurant_id}"
                    ):

                        st.session_state.selected_restaurant = (
                            restaurant_id
                        )

                        st.rerun()

    restaurant_id = st.session_state.selected_restaurant

    if restaurant_id:

        st.divider()

        st.subheader(
            f"Menu — {restaurant_id}"
        )

        success, menu = api_request(
            "GET",
            f"/api/restaurants/{restaurant_id}/menu"
        )

        if success:

            dishes = menu

            if isinstance(menu, dict):

                dishes = menu.get(
                    "dishes",
                    menu.get("menu", [])
                )

            for dish in dishes:

                with st.container(border=True):

                    col1, col2 = st.columns([3, 1])

                    with col1:

                        st.write(
                            f"**{dish.get('name', 'Dish')}**"
                        )

                        st.write(
                            f"₹{dish.get('price', 'N/A')}"
                        )

                        st.caption(
                            f"Diet: {dish.get('veg_type', 'N/A')} | "
                            f"Jain friendly: {dish.get('jain_friendly', False)}"
                        )

                        if dish.get("allergens"):

                            st.caption(
                                "Allergens: "
                                + ", ".join(dish["allergens"])
                            )

                    with col2:

                        quantity = st.number_input(
                            "Quantity",
                            min_value=1,
                            max_value=10,
                            value=1,
                            key=f"qty_{dish.get('id')}"
                        )

                        if st.button(
                            "Add to Cart",
                            key=f"add_{dish.get('id')}"
                        ):

                            success, result = api_request(
                                "POST",
                                "/api/cart/add",
                                {
                                    "dish_id": dish.get("id"),
                                    "quantity": quantity
                                }
                            )

                            if success:

                                st.success(
                                    "Added to cart!"
                                )

                            else:
                                show_error(result)

        else:
            show_error(menu)


# --------------------------------------------------
# CART
# --------------------------------------------------

def cart_page():

    st.header("🛒 Your Cart")

    success, result = api_request(
        "GET",
        "/api/cart"
    )

    if not success:

        show_error(result)
        return

    st.session_state.cart = result

    items = (
        result.get("items", [])
        if isinstance(result, dict)
        else []
    )

    if not items:

        st.info("Your cart is empty.")
        return

    for item in items:

        st.write(
            f"**{item.get('name', item.get('dish_name', 'Item'))}**"
        )

        st.write(
            f"Quantity: {item.get('quantity', 1)}"
        )

        st.write(
            f"Price: ₹{item.get('price', 0)}"
        )

    total = result.get("total", 0)

    st.divider()

    st.subheader(
        f"Total: ₹{total}"
    )

    if st.button(
        "Preview Order",
        use_container_width=True
    ):

        success, preview = api_request(
            "POST",
            "/api/orders/preview"
        )

        if success:

            st.session_state.preview = preview
            st.rerun()

        else:
            show_error(preview)

    preview = st.session_state.preview

    if preview:

        st.divider()

        st.subheader(
            "Order Preview"
        )

        st.json(preview)

        st.warning(
            "Your order has NOT been placed. "
            "Review the details before confirming."
        )

        if st.button(
            "Confirm and Place Order",
            type="primary",
            use_container_width=True
        ):

            confirmation_id = preview.get(
                "confirmation_id"
            )

            if not confirmation_id:

                st.error(
                    "Confirmation ID missing. Preview the order again."
                )

                return

            success, order = api_request(
                "POST",
                "/api/orders/place",
                {
                    "confirmation_id": confirmation_id
                }
            )

            if success:

                st.session_state.last_order = order
                st.session_state.preview = None

                st.success(
                    "Order placed successfully!"
                )

                st.json(order)

            else:
                show_error(order)


# --------------------------------------------------
# ORDER TRACKING
# --------------------------------------------------

def tracking_page():

    st.header("📦 Track Your Order")

    order_id = st.text_input(
        "Enter Order ID"
    )

    if st.button("Track Order"):

        if not order_id:

            st.warning(
                "Enter an order ID."
            )

            return

        success, result = api_request(
            "GET",
            f"/api/orders/{order_id}"
        )

        if success:

            st.success(
                "Order details"
            )

            st.json(result)

        else:
            show_error(result)

    if st.session_state.last_order:

        st.divider()

        st.subheader(
            "Recently Placed Order"
        )

        st.json(
            st.session_state.last_order
        )


# --------------------------------------------------
# AI ASSISTANT
# --------------------------------------------------

def ai_page():

    st.header("🤖 Ask Twiggy Genie")

    st.caption(
        "Find food, explore menus and manage your cart using natural language."
    )

    st.info(
        "Example: Find vegetarian Indian restaurants in Pune "
        "under ₹500."
    )

    for message in st.session_state.messages:

        with st.chat_message(message["role"]):

            st.markdown(
                message["content"]
            )

    prompt = st.chat_input(
        "What would you like to eat today?"
    )

    if prompt:

        st.session_state.messages.append(
            {
                "role": "user",
                "content": prompt
            }
        )

        with st.chat_message("user"):

            st.markdown(prompt)

        with st.chat_message("assistant"):

            with st.spinner(
                "Twiggy Genie is thinking..."
            ):

                try:

                    answer, updated_history, trace = run_agent(
                        message=prompt,
                        token=st.session_state.token,
                        history=st.session_state.agent_history
                    )

                    st.session_state.agent_history = (
                        updated_history
                    )

                    st.markdown(answer)

                    if trace:

                        with st.expander(
                            "AI Tool Activity"
                        ):

                            st.json(trace)

                    st.session_state.messages.append(
                        {
                            "role": "assistant",
                            "content": answer
                        }
                    )

                except Exception as error:

                    error_message = (
                        f"AI assistant error: {str(error)}"
                    )

                    st.error(error_message)

                    st.session_state.messages.append(
                        {
                            "role": "assistant",
                            "content": error_message
                        }
                    )


# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

def main():

    if not st.session_state.token:

        login()
        return

    sidebar()

    st.title("🍔 Twiggy Genie")

    st.caption(
        "Order smarter. Eat better. Powered by AI."
    )

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "Restaurants",
            "My Cart",
            "Track Order",
            "AI Assistant"
        ]
    )

    with tab1:
        restaurant_page()

    with tab2:
        cart_page()

    with tab3:
        tracking_page()

    with tab4:
        ai_page()


if __name__ == "__main__":
    main()