#!/bin/bash
# 글 대표 그림 변환 도구. macOS 기본 sips만 사용(외부 패키지 없음).
# 원본 이미지를 가로 1600px · 3:2 비율로 가운데 자르기 · JPEG(품질 80)로 줄여
# biz/posts/images/<슬러그>.jpg 로 저장한다.
#
# 사용법:
#   tools/prep_image.sh <원본.png> <슬러그>
#
# 결과: biz/posts/images/<슬러그>.jpg (목표 400KB 이하, 용량을 화면에 출력)
set -euo pipefail

if [ $# -ne 2 ]; then
  echo "사용법: tools/prep_image.sh <원본.png> <슬러그>" >&2
  exit 1
fi

SRC="$1"
SLUG="$2"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="$ROOT_DIR/biz/posts/images"
OUT="$OUT_DIR/${SLUG}.jpg"
TMP="$(mktemp -t prep_image).png"

if [ ! -f "$SRC" ]; then
  echo "[오류] 원본 파일을 찾을 수 없습니다: $SRC" >&2
  exit 1
fi

mkdir -p "$OUT_DIR"

# 1) 원본 크기 확인
read -r ORIG_W ORIG_H <<EOF
$(sips -g pixelWidth -g pixelHeight "$SRC" | awk '/pixelWidth|pixelHeight/{print $2}' | tr '\n' ' ')
EOF

TARGET_W=1600
TARGET_H=1067   # 1600 x (2/3), 3:2 비율

# 2) 목표 비율(3:2)에 맞게 가운데 자를 크기를 원본 기준으로 계산
#    원본이 3:2보다 가로가 넓으면 좌우를, 세로가 길면 위아래를 자른다.
CROP_W=$ORIG_W
CROP_H=$(( ORIG_W * 2 / 3 ))
if [ "$CROP_H" -gt "$ORIG_H" ]; then
  CROP_H=$ORIG_H
  CROP_W=$(( ORIG_H * 3 / 2 ))
fi

# 3) sips로 가운데 자르기(cropToHeightWidth는 중앙 기준) 후 1600px로 리사이즈, JPEG 변환
cp "$SRC" "$TMP"
sips --cropToHeightWidth "$CROP_H" "$CROP_W" "$TMP" >/dev/null
sips --resampleWidth "$TARGET_W" "$TMP" >/dev/null
sips -s format jpeg -s formatOptions 80 "$TMP" --out "$OUT" >/dev/null

rm -f "$TMP"

SIZE_BYTES=$(stat -f%z "$OUT" 2>/dev/null || stat -c%s "$OUT")
SIZE_KB=$(( SIZE_BYTES / 1024 ))

echo "완료: $OUT"
echo "용량: ${SIZE_KB}KB (목표 400KB 이하)"
if [ "$SIZE_KB" -gt 400 ]; then
  echo "[경고] 용량이 400KB를 넘습니다. 원본 해상도가 매우 크거나 복잡한 이미지일 수 있습니다. 필요하면 품질을 낮춰 재변환하세요." >&2
fi
