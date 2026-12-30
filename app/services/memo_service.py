import uuid

# SQLAlchemy
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

# app
from app.models.memo import Memo
from app.schemas.memo import MemoUpdate
from app.models.ai_job import AiJob



# 찾기
async def get_user_memo(
    session: AsyncSession,
    memo_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Memo | None:
    stmt = select(Memo).where(
        Memo.id == memo_id,
        Memo.user_id == user_id,
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()

# 목록
async def list_user_memos(
    session: AsyncSession,
    user_id: uuid.UUID,
    limit: int,
    offset: int,
) -> list[Memo]:
    stmt = select(Memo).where(
        Memo.user_id == user_id
    ).order_by(Memo.is_pinned.desc(), Memo.created_at.desc(), Memo.id).limit(limit).offset(offset)
    result = await session.execute(stmt)
    return list(result.scalars().all())

# 수정    
async def update_user_memo(
    session: AsyncSession,
    memo: Memo,
    data: MemoUpdate,
) -> Memo:
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(memo, field, value)
    await session.commit()
    await session.refresh(memo)
    return memo

# 삭제
async def delete_user_memo(
    session: AsyncSession,
    memo: Memo,
) -> None:
    stmt = update(AiJob).where(
        AiJob.user_id == memo.user_id,
        AiJob.result_ref_type == "memo",
        AiJob.result_ref_id == memo.id,
    ).values(result_ref_id=None)
    await session.execute(stmt)
    await session.delete(memo)
    await session.commit()