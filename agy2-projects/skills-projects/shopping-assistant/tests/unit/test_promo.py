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


def test_redeem_promo_code_success() -> None:
    # Clear used set
    USED_PROMO_CODES.clear()

    # Test valid code
    result = redeem_promo_code("WELCOME10")
    assert "Success" in result
    assert "10.0% discount" in result
    assert "WELCOME10" in USED_PROMO_CODES


def test_redeem_promo_code_already_used() -> None:
    # Clear and set used
    USED_PROMO_CODES.clear()
    redeem_promo_code("WELCOME10")

    # Try redeeming again
    result = redeem_promo_code("WELCOME10")
    assert "Error" in result
    assert "already been redeemed" in result


def test_redeem_promo_code_invalid() -> None:
    result = redeem_promo_code("INVALID99")
    assert "Error" in result
    assert "invalid" in result
