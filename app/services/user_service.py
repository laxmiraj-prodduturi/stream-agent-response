from fastapi import APIRouter, HTTPException

from app.schemas.user import User

router = APIRouter(prefix="/users", tags=["users"])


@router.post("/", response_model=User, status_code=201, summary="Register a new user")
async def register_user(user: User) -> User:
    # In production, persist to a database and return the created record
    return user


@router.get("/{user_id}", response_model=User, summary="Get a user by ID")
async def get_user(user_id: int) -> User:
    if user_id <= 0:
        raise HTTPException(status_code=404, detail="User not found")
    # Stub: replace with a real database lookup
    return User(name="laxmi", age=28)
