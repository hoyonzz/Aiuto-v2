import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

# app
from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.memo import MemoResponse, MemoUpdate
from app.services.memo_service import (get_user_memo, list_user_memos, update_user_memo, delete_user_memo)


router = APIRouter()


@router.get("", response_model=list[MemoResponse], summary="내 메모 목록")
async def list_memos(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[MemoResponse]:
    memos = await list_user_memos(db, current_user.id, limit=limit, offset=offset)
    result = []
    for m in memos:
        result.append(MemoResponse.model_validate(m))
    return result 

@router.get("/{memo_id}", response_model=MemoResponse, summary="메모 단건 조회")
async def read_memo(
    memo_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MemoResponse:
    memo = await get_user_memo(db, memo_id, current_user.id)
    if memo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="메모를 찾을 수 없거나 접근 권한이 없습니다.",
        )
    return MemoResponse.model_validate(memo)

@router.patch("/{memo_id}", response_model=MemoResponse, summary="메모 수정")
async def update_memo(
    memo_id: uuid.UUID,
    data: MemoUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MemoResponse:
    memo = await get_user_memo(db, memo_id, current_user.id)
    if memo is None:
        raise HTTPException(
            status_code = status.HTTP_404_NOT_FOUND,
            detail="메모를 찾을 수 없거나 접근 권한이 없습니다."
        )
    memo = await update_user_memo(db, memo, data)
    return MemoResponse.model_validate(memo)

@router.delete("/{memo_id}", status_code=status.HTTP_204_NO_CONTENT, summary="메모 삭제")
async def delete_memo(
    memo_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> None:
    memo = await get_user_memo(db, memo_id, current_user.id)
    if memo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="메모를 찾을 수 없거나 접근 권한이 없습니다."
        )
    await delete_user_memo(db, memo)