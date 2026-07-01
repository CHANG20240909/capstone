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

from app.agent import USED_PROMO_CODES, redeem_promo_code


def test_redeem_discount_success() -> None:
    """Tests that a valid promotional code successfully applies and is marked as used."""
    USED_PROMO_CODES.clear()

    # Apply WELCOME10 code (valid code)
    result = redeem_promo_code("WELCOME10")
    assert "Success" in result
    assert "10.0% discount" in result
    assert "WELCOME10" in USED_PROMO_CODES


def test_redeem_discount_double_redemption_protection() -> None:
    """Tests that an already applied promotional code cannot be redeemed again."""
    USED_PROMO_CODES.clear()

    # First redemption
    redeem_promo_code("SAVE20")

    # Attempt second redemption (double redemption exploit boundary)
    result = redeem_promo_code("SAVE20")
    assert "Error" in result
    assert "already been redeemed" in result


def test_redeem_discount_invalid_code() -> None:
    """Tests that an invalid discount code is rejected."""
    result = redeem_promo_code("INVALID123")
    assert "Error" in result
    assert "is invalid" in result


def test_redeem_discount_whitespace_resilience() -> None:
    """Tests that surrounding whitespace is stripped and correctly evaluated."""
    USED_PROMO_CODES.clear()

    result = redeem_promo_code("  SHOP50   ")
    assert "Success" in result
    assert "SHOP50" in USED_PROMO_CODES
