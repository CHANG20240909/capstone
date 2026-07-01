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

import pytest
from pydantic import ValidationError

from app.agent import (
    LOYALTY_REGISTRY,
    PROCESSED_PURCHASES,
    AwardLoyaltyPointsInput,
    award_loyalty_points,
)


def test_award_loyalty_points_success() -> None:
    # Clear test state
    LOYALTY_REGISTRY.clear()
    PROCESSED_PURCHASES.clear()

    # Define valid input
    data = AwardLoyaltyPointsInput(
        user_id="user123", points=500, purchase_id="PURCHASE-999"
    )
    result = award_loyalty_points(data)

    assert "Success" in result
    assert LOYALTY_REGISTRY["user123"] == 500
    assert "PURCHASE-999" in PROCESSED_PURCHASES


def test_award_loyalty_points_duplicate() -> None:
    LOYALTY_REGISTRY.clear()
    PROCESSED_PURCHASES.clear()

    data = AwardLoyaltyPointsInput(
        user_id="user123", points=500, purchase_id="PURCHASE-999"
    )
    award_loyalty_points(data)

    # Attempt to redeem points again for the same purchase
    result = award_loyalty_points(data)
    assert "Error" in result
    assert LOYALTY_REGISTRY["user123"] == 500  # Should not double award


def test_award_loyalty_points_validation_negative_points() -> None:
    with pytest.raises(ValidationError):
        AwardLoyaltyPointsInput(
            user_id="user123", points=-10, purchase_id="PURCHASE-999"
        )


def test_award_loyalty_points_validation_excessive_points() -> None:
    with pytest.raises(ValidationError):
        AwardLoyaltyPointsInput(
            user_id="user123", points=10001, purchase_id="PURCHASE-999"
        )


def test_award_loyalty_points_validation_invalid_purchase_id() -> None:
    with pytest.raises(ValidationError):
        AwardLoyaltyPointsInput(
            user_id="user123", points=100, purchase_id="INVALID-ID-123"
        )
