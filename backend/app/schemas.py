from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar('T')


class ApiResponse(BaseModel, Generic[T]):
    data: T
    message: str | None = None


class ApiErrorResponse(BaseModel):
    error: str
    message: str


# Add our Pydantic schemas here
# Example:
# class UserResponse(BaseModel):
#   id: str
#   email: str
#   createdAt: str
#   updatedAt: str
#
# class CreateUserRequest(BaseModel):
#   email: str
#   password: str
