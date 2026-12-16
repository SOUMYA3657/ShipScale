from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
Password = Annotated[str, Field(min_length=12, max_length=128)]


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Credentials(Input):
    model_config = ConfigDict(str_strip_whitespace=False, extra="forbid")
    email: EmailStr
    password: Annotated[str, Field(min_length=1, max_length=128)]


class Registration(Credentials):
    name: Name
    password: Password


class Profile(Input):
    name: Name


class Address(Input):
    name: Name
    street: Annotated[str, Field(min_length=3, max_length=160)]
    city: Annotated[str, Field(min_length=2, max_length=100)]
    region: Annotated[str, Field(min_length=2, max_length=100)]
    postal: Annotated[str, Field(min_length=2, max_length=20)]
    country: Annotated[str, Field(min_length=2, max_length=70)]


class CartQuantity(Input):
    quantity: Annotated[int, Field(ge=0, le=99)]


class Pay(Input):
    scenario: Literal["approve", "decline", "pending", "timeout"]


class Transition(Input):
    status: Literal["processing", "shipped", "delivered", "cancelled"]


class ProductInput(Input):
    sku: Annotated[str, Field(min_length=2, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")]
    name: Annotated[str, Field(min_length=2, max_length=120)]
    category: Annotated[str, Field(min_length=2, max_length=48)]
    variant: Annotated[str, Field(max_length=80)] = ""
    description: Annotated[str, Field(min_length=3, max_length=2000)]
    image: Annotated[str, Field(max_length=500, pattern=r"^(/images/[A-Za-z0-9_./-]+|https://[^ ]+)?$")] = ""
    price: Annotated[int, Field(ge=1, le=100_000_000)]
    low_threshold: Annotated[int, Field(ge=0, le=10_000)] = 5


class Stock(Input):
    delta: Annotated[int, Field(ge=-100_000, le=100_000)]
    reason: Annotated[str, Field(min_length=3, max_length=140)]


class CustomerStatus(Input):
    active: bool
