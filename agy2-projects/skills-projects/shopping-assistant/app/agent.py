# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os

import google.auth
from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

try:
    _, project_id = google.auth.default()
except Exception:
    project_id = "mock-gcp-project"

os.environ["GOOGLE_CLOUD_PROJECT"] = project_id or "mock-gcp-project"
os.environ["GOOGLE_CLOUD_LOCATION"] = "global"
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"

from pydantic import BaseModel, Field, field_validator

# Simulated in-memory database of active and used promo codes
ACTIVE_PROMO_CODES = {"WELCOME10": 10.0, "SAVE20": 20.0, "SHOP50": 50.0}
USED_PROMO_CODES = set()

# Simulated database of user loyalty points and processed purchase records
LOYALTY_REGISTRY = {}
PROCESSED_PURCHASES = set()


class AwardLoyaltyPointsInput(BaseModel):
    user_id: str = Field(
        ...,
        min_length=1,
        description="The unique identification string of the customer.",
    )
    points: int = Field(
        ...,
        gt=0,
        le=10000,
        description="The number of points to award. Must be between 1 and 10000.",
    )
    purchase_id: str = Field(
        ...,
        min_length=1,
        description="The purchase transaction identifier, e.g. PURCHASE-12345.",
    )

    @field_validator("purchase_id")
    @classmethod
    def validate_purchase_format(cls, value: str) -> str:
        if not value.startswith("PURCHASE-"):
            raise ValueError(
                "purchase_id must follow the pattern 'PURCHASE-<identifier>'"
            )
        return value


def redeem_promo_code(code: str) -> str:
    """Redeems a single-use promotional discount code for the store.

    Args:
        code: The uppercase alphanumeric discount code to redeem.

    Returns:
        A string indicating if the promo code was successfully redeemed and its value,
        or an error message indicating if it is invalid or already used.
    """
    code_upper = code.strip().upper()
    if code_upper in USED_PROMO_CODES:
        return f"Error: Promo code '{code_upper}' has already been redeemed."
    if code_upper not in ACTIVE_PROMO_CODES:
        return f"Error: Promo code '{code_upper}' is invalid."

    discount = ACTIVE_PROMO_CODES[code_upper]
    USED_PROMO_CODES.add(code_upper)
    return f"Success! Promo code '{code_upper}' redeemed for a {discount}% discount."


def award_loyalty_points(args: AwardLoyaltyPointsInput) -> str:
    """Awards loyalty points to a user's account after a successful purchase.

    Args:
        args: A validated schema containing user_id, points, and purchase_id.

    Returns:
        A string message indicating whether points were successfully awarded,
        or if the transaction was rejected (e.g. if it was already processed).
    """
    if args.purchase_id in PROCESSED_PURCHASES:
        return f"Error: Points for purchase '{args.purchase_id}' have already been awarded."

    current_points = LOYALTY_REGISTRY.get(args.user_id, 0)
    LOYALTY_REGISTRY[args.user_id] = current_points + args.points
    PROCESSED_PURCHASES.add(args.purchase_id)
    return f"Success! Awarded {args.points} points to user '{args.user_id}' for purchase '{args.purchase_id}'."


root_agent = Agent(
    name="shopping_assistant",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=(
        "You are an AI shopping assistant for our online retail store. "
        "Help customers browse products, manage discounts, and handle loyalty point programs. "
        "You can redeem promotional discount codes using redeem_promo_code, and award loyalty "
        "points for successful purchases using award_loyalty_points."
    ),
    tools=[redeem_promo_code, award_loyalty_points],
)

app = App(
    root_agent=root_agent,
    name="app",
)
