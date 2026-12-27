import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
)
from sqlalchemy import CheckConstraint as Check
from sqlalchemy import Column as C
from sqlalchemy import ForeignKey as FK
from sqlalchemy import Integer as I
from sqlalchemy import String as S
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def pk():
    return C(S, primary_key=True, default=lambda: str(uuid.uuid4()))


def text():
    return C(S, nullable=False)


def ref(table, primary=False):
    return C(S, FK(table + ".id"), primary_key=primary, nullable=False, index=not primary)


class User(Base):
    __tablename__ = "users"
    id = pk()
    email = C(S, unique=True, nullable=False)
    password = text()
    version = C(I, nullable=False, default=0)


class Profile(Base):
    __tablename__ = "profiles"
    user_id = ref("users", True)
    city = text()
    diet = text()
    allergens = C(JSON, nullable=False)
    budget = C(I)
    revision = C(I, nullable=False, default=0)
    __table_args__ = (Check("diet in ('veg','jain','eggetarian','nonveg')"), Check("budget>0"))


class Address(Base):
    __tablename__ = "addresses"
    user_id = ref("users", True)
    address = text()
    lat = C(Float)
    lng = C(Float)
    __table_args__ = (
        Check(
            "(lat is null)=(lng is null) and lat between -90 and 90 and lng between -180 and 180"
        ),
    )


class Restaurant(Base):
    __tablename__ = "restaurants"
    id = pk()
    name = text()
    city = C(S, index=True, nullable=False)
    cuisine = text()
    description = text()
    lat = C(Float, nullable=False)
    lng = C(Float, nullable=False)
    rating = C(Float, nullable=False)
    open_hours = text()
    is_open = C(Boolean, nullable=False)
    price_band = C(I, nullable=False)


class Dish(Base):
    __tablename__ = "dishes"
    id = pk()
    restaurant_id = ref("restaurants")
    name = text()
    veg_type = text()
    jain_friendly = C(Boolean, nullable=False)
    spice_level = C(I, nullable=False)
    price = C(I, nullable=False)
    prep_minutes = C(I, nullable=False)
    rating = C(Float, nullable=False)
    known = C(Boolean, nullable=False)
    __table_args__ = (Check("price>0 and prep_minutes>0 and spice_level between 0 and 5"),)


class Allergen(Base):
    __tablename__ = "allergens"
    id = pk()


class Contains(Base):
    __tablename__ = "dish_allergens"
    dish_id = ref("dishes", True)
    allergen_id = ref("allergens", True)


def payload():
    return C(JSON, nullable=False)


class Cart(Base):
    __tablename__ = "carts"
    id = ref("users", True)
    version = C(I, nullable=False, default=0)


class Item(Base):
    __tablename__ = "cart_items"
    cart_id = ref("carts", True)
    dish_id = ref("dishes", True)
    qty = C(I, nullable=False)
    __table_args__ = (Check("qty between 1 and 50"),)


class Constraints(Base):
    __tablename__ = "cart_constraints"
    cart_id = ref("carts", True)
    rules = payload()


class Confirmation(Base):
    __tablename__ = "confirmations"
    id = pk()
    user_id = ref("users")
    preview = payload()
    expires = C(DateTime(timezone=True), nullable=False)
    used = C(Boolean, default=False, nullable=False)


class Approval(Base):
    __tablename__ = "approvals"
    id = pk()
    confirmation_id = C(S, FK("confirmations.id"), unique=True, nullable=False)
    approved = C(Boolean, default=False, nullable=False)


class Order(Base):
    __tablename__ = "orders"
    id = pk()
    user_id = ref("users")
    confirmation_id = C(S, FK("confirmations.id"), unique=True, nullable=False)
    created = C(DateTime(timezone=True), nullable=False)
    total = C(I, nullable=False)
    delivery = payload()
    __table_args__ = (Check("total>0"),)


class Line(Base):
    __tablename__ = "order_items"
    order_id = ref("orders", True)
    dish_id = ref("dishes", True)
    qty = C(I, nullable=False)
    price = C(I, nullable=False)
    __table_args__ = (Check("qty>0 and price>0"),)


class Event(Base):
    __tablename__ = "order_events"
    order_id = ref("orders", True)
    status = C(S, primary_key=True)
    at = C(DateTime(timezone=True), nullable=False)


class Conversation(Base):
    __tablename__ = "conversations"
    id = pk()
    user_id = ref("users")
    state = payload()


class Message(Base):
    __tablename__ = "messages"
    id = pk()
    conversation_id = ref("conversations")
    role = text()
    body = text()
    created = C(DateTime(timezone=True), nullable=False)


class ToolLog(Base):
    __tablename__ = "tool_logs"
    id = pk()
    user_id = ref("users")
    name = text()
    success = C(Boolean, nullable=False)
    created = C(DateTime(timezone=True), nullable=False)


class Preference(Base):
    __tablename__ = "preferences"
    user_id = ref("users", True)
    settings = payload()
