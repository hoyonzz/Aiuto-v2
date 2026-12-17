#!/usr/bin/env bash
# 매일 DB를 SQL 파일로 꺼내 압축하고, 서버에 7일 보관한다
set -euo pipefail

cd /home/ubuntu/Aiuto-v2
BACKUP_DIR=/home/ubuntu/backups
STAMP=$(date +%Y%m%d_%H%M)
TMP="$BACKUP_DIR/.aiuto_$STAMP.sql.gz.part"
OUT="$BACKUP_DIR/aiuto_$STAMP.sql.gz"

mkdir -p "$BACKUP_DIR"

# 1. 컨테이너 안의 접속 정보로 pg_dump → 압축해서 임시 이름으로 저장
docker compose -f docker-compose.prod.yml exec -T postgres \
  sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner' \
  | gzip > "$TMP"

# 2. 끝까지 성공했을 때만 진짜 이름으로 바꾼다
mv "$TMP" "$OUT"

# 3. 7일 지난 백업과, 실패해서 남은 임시 파일을 지운다
find "$BACKUP_DIR" -name 'aiuto_*.sql.gz' -mtime +7 -delete
find "$BACKUP_DIR" -name '.aiuto_*.part' -mmin +60 -delete

echo "$(date '+%F %T') 백업 완료: $OUT ($(du -h "$OUT" | cut -f1))"
