# sql
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# app
from app.models.user import User



async def get_user_by_email(session: AsyncSession, email: str) -> User | None:
    stmt = select(User).where(User.email == email)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()