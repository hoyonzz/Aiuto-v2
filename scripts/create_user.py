"""가입을 닫아 둔 서버에서 계정 하나를 직접 만든다. 비밀번호는 실행한 뒤에 입력하고, 입력하는 동안 화면에 보이지 않는다.

실행(내 PC, 프로젝트 루트):  python -m scripts.create_user 이메일
실행(서버, 운영판 compose):   docker compose -f docker-compose.prod.yml run --rm api python -m scripts.create_user 이메일
"""
import sys
from getpass import getpass

from pydantic import ValidationError
import sqlalchemy as sa

from app.core.db import get_sync_db
from app.core.security import hash_password
from app.models.user import User
from app.schemas.user import UserCreate


def create_user(email: str, password: str, password_confirm: str) -> str:
    # 가입 API와 같은 검사를 거친다(이메일 형식, 8자 이상, 비밀번호 확인)
    data = UserCreate(email=email, password=password, password_confirm=password_confirm)

    with get_sync_db() as session:
        exists = session.execute(
            sa.select(User.id).where(User.email == data.email)
        ).scalar_one_or_none()
        if exists:
            raise ValueError("이미 등록된 이메일입니다.")
        session.add(User(email=data.email, password_hash=hash_password(data.password)))
    return data.email


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("사용법: python -m scripts.create_user 이메일")
    try:
        email = create_user(sys.argv[1], getpass("비밀번호(8자 이상): "), getpass("비밀번호 확인: "))
    except ValidationError as e:
        # e를 그대로 찍으면 입력한 비밀번호가 화면에 나온다
        sys.exit("\n".join(error["msg"] for error in e.errors()))
    except ValueError as e:
        sys.exit(str(e))
    print(f"계정을 만들었습니다: {email}")
