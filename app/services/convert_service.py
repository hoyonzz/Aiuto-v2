import uuid
from zoneinfo import ZoneInfo

# SQLAlchemy
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

# app
from app.models.ai_job import AiJob
from app.models.schedule import Schedule
from app.models.task import Task
from app.models.memo import Memo
from app.schemas.convert import ToMemo, ToSchedule, ToTask


Item = Task | Schedule | Memo
KST = ZoneInfo("Asia/Seoul")
TITLE_MAX = 255


class ConvertError(ValueError):
    """바꿀 수 없는 요청. API가 422로 바꿔 돌려준다."""

# 읽을 때는 잠그고, 없거나 남의 것이면 None
async def get_item_for_update(
    session: AsyncSession,
    model: type[Item],
    item_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Item | None:
    stmt  = select(model).where(
        model.id == item_id,
        model.user_id == user_id,
    ).with_for_update()
    result = await session.execute(stmt)
    return result.scalar_one_or_none()

# 원래것을 지우고 새것으로 바꿈
async def replace_item(
    session: AsyncSession,
    old: Item,
    new: Item,
    old_type: str,
    new_type: str,
) -> Item:
    session.add(new)
    await session.flush()

    # 2. AI 작업 기록이 새것을 가리키게 바꿈
    stmt = update(AiJob).where(
        AiJob.user_id == old.user_id,
        AiJob.result_ref_type == old_type,
        AiJob.result_ref_id == old.id, 
    ).values(result_ref_type=new_type, result_ref_id=new.id)

    # 3 원래것을 지운다
    await session.execute(stmt)
    await session.delete(old)

    # 4 한번에 저장하고, 새것을 다시 읽어 돌려준다.
    await session.commit()
    await session.refresh(new)
    return new

# 새것 만들기: 원래 내용을 바꿀 종류에 맞게 옮겨 적기
def build_new_item(old: Item, data: ToTask | ToSchedule | ToMemo) -> Item:
    if isinstance(old, Memo):
        text = old.content
    else:
        text = old.title

    if isinstance(data, ToMemo):
        return Memo(
            user_id = old.user_id,
            content=data.content or text,
            created_at=old.created_at,
        )

    # 할일과 일정은 제목이 필요해서 긴 메모를 마음대로 자르지 않는다.
    title = data.title or text
    if len(title) > TITLE_MAX or "\n" in title:
        raise ConvertError("내용이 길어서 제목을 직접 입력해 주세요.")

    if isinstance(data, ToSchedule):
        return Schedule(
            user_id = old.user_id,
            title = title,
            start_at = data.start_at,
            created_at = old.created_at,
        )

    due_date = data.due_date
    if isinstance(old, Schedule) and "due_date" not in data.model_fields_set:
        due_date = old.start_at.astimezone(KST).date()

    return Task(
        user_id = old.user_id,
        title = title,
        due_date=due_date,
        created_at=old.created_at,
    )

# 잠그고 읽기 -> 새것 만들기 -> 바꿔끼우기
async def convert_item(
    session: AsyncSession,
    model: type[Item],
    old_type: str,
    item_id: uuid.UUID,
    user_id: uuid.UUID,
    data: ToTask | ToSchedule | ToMemo,
) -> Item | None:
    old = await get_item_for_update(session, model, item_id, user_id)
    if old is None:
        return None
    if data.to == old_type:
        raise ConvertError("이미 같은 종류입니다.")
    new = build_new_item(old, data)
    return await replace_item(session, old, new, old_type, data.to)