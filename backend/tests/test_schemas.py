"""Pydantic schema validation tests."""

import pytest
from pydantic import ValidationError

from app.schemas.auth import (
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    SignupRequest,
)


class TestSignupRequest:
    def test_valid(self):
        s = SignupRequest(email="a@b.com", password="Strong123!")
        assert s.email == "a@b.com"  # noqa: S101

    def test_password_too_short(self):
        with pytest.raises(ValidationError):
            SignupRequest(email="a@b.com", password="short")

    def test_password_too_long(self):
        with pytest.raises(ValidationError):
            SignupRequest(email="a@b.com", password="x" * 129)

    def test_invalid_email(self):
        with pytest.raises(ValidationError):
            SignupRequest(email="not-an-email", password="Strong123!")

    def test_full_name_optional(self):
        s = SignupRequest(email="a@b.com", password="Strong123!")
        assert s.full_name is None  # noqa: S101


class TestLoginRequest:
    def test_valid(self):
        s = LoginRequest(email="a@b.com", password="any")
        assert s.email == "a@b.com"  # noqa: S101

    def test_invalid_email(self):
        with pytest.raises(ValidationError):
            LoginRequest(email="bad", password="any")


class TestPasswordResetConfirm:
    def test_valid(self):
        s = PasswordResetConfirm(token="abc", new_password="Strong123!")
        assert s.token == "abc"  # noqa: S101

    def test_password_too_short(self):
        with pytest.raises(ValidationError):
            PasswordResetConfirm(token="abc", new_password="short")


class TestPasswordResetRequest:
    def test_valid(self):
        s = PasswordResetRequest(email="a@b.com")
        assert s.email == "a@b.com"  # noqa: S101

    def test_invalid_email(self):
        with pytest.raises(ValidationError):
            PasswordResetRequest(email="bad")
