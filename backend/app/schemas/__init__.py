"""Pydantic request models. Enumerations mirror the DB CHECK constraints."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Priority = Literal["Low", "Medium", "High", "Critical"]
Role = Literal["Admin", "Tester"]
RequirementStatus = Literal["Draft", "Approved", "Implemented", "Retired"]
TestCaseStatus = Literal["Draft", "Ready", "Deprecated"]
Result = Literal["Pass", "Fail", "Blocked", "Skipped"]
DefectStatus = Literal["Open", "In Progress", "Resolved", "Closed", "Reopened"]

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
LongText = Annotated[str, StringConstraints(max_length=5000)]
RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
Username = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$")
]
Email = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"),
]
NewPassword = Annotated[str, StringConstraints(min_length=12, max_length=128)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginRequest(_Strict):
    """Credentials for POST /auth/login."""

    username: Annotated[str, StringConstraints(min_length=1, max_length=50)]
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class ChangePasswordRequest(_Strict):
    """Body for POST /auth/change-password."""

    current_password: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    new_password: NewPassword


class ResetPasswordRequest(_Strict):
    """Body for POST /users/{id}/reset-password."""

    new_password: NewPassword


class UserCreate(_Strict):
    """Body for POST /users."""

    username: Username
    email: Email
    password: NewPassword
    role: Role = "Tester"


class UserUpdate(_Strict):
    """Body for PATCH /users/{id}."""

    email: Email | None = None
    role: Role | None = None
    is_active: bool | None = None


class RequirementCreate(_Strict):
    """Body for POST /requirements."""

    title: Title
    description: LongText = ""
    priority: Priority
    status: RequirementStatus = "Draft"


class RequirementUpdate(_Strict):
    """Body for PATCH /requirements/{id}."""

    title: Title | None = None
    description: LongText | None = None
    priority: Priority | None = None
    status: RequirementStatus | None = None


class TestCaseCreate(_Strict):
    """Body for POST /test-cases."""

    title: Title
    preconditions: LongText = ""
    steps: RequiredText
    expected_result: RequiredText
    priority: Priority
    status: TestCaseStatus = "Draft"
    requirement_ids: list[Annotated[int, Field(ge=1)]] = Field(default_factory=list, max_length=100)


class TestCaseUpdate(_Strict):
    """Body for PATCH /test-cases/{id}."""

    title: Title | None = None
    preconditions: LongText | None = None
    steps: RequiredText | None = None
    expected_result: RequiredText | None = None
    priority: Priority | None = None
    status: TestCaseStatus | None = None


class ExecutionCreate(_Strict):
    """Body for POST /test-cases/{id}/executions."""

    result: Result
    environment: ShortText = ""
    build_version: ShortText = ""
    notes: LongText = ""


class DefectCreate(_Strict):
    """Body for POST /defects."""

    title: Title
    description: LongText = ""
    severity: Priority
    execution_id: int | None = Field(default=None, ge=1)
    assigned_to: int | None = Field(default=None, ge=1)


class DefectUpdate(_Strict):
    """Body for PATCH /defects/{id}; execution_id and assigned_to may be set to null."""

    title: Title | None = None
    description: LongText | None = None
    severity: Priority | None = None
    execution_id: int | None = Field(default=None, ge=1)
    assigned_to: int | None = Field(default=None, ge=1)


class DefectTransition(_Strict):
    """Body for POST /defects/{id}/transition."""

    status: DefectStatus
