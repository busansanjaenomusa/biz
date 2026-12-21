# posts_src — 실무 소식 게시판 글 작성 가이드

biz 사이트 「실무 소식」 게시판에 올릴 글의 원본을 관리하는 폴더입니다.

## 분류 (5개로 고정)

게시판 분류는 아래 5개로 고정되어 있습니다. **분류는 이 5개 중 하나만** 쓸 수 있습니다 — 그 밖의 값을 `category`에 적으면 `tools/build_posts.py`가 빌드를 멈추고 오류 메시지를 냅니다.

| 분류(한글, `category`에 적는 값) | 주소용 영문 슬러그 | 모아보기 페이지 |
| --- | --- | --- |
| 근로계약·채용 | `contract` | `/biz/posts/category/contract/` |
| 임금·수당 | `wage` | `/biz/posts/category/wage/` |
| 근로시간·휴가 | `hours-leave` | `/biz/posts/category/hours-leave/` |
| 4대보험 | `insurance` | `/biz/posts/category/insurance/` |
| 해고·퇴직 | `exit` | `/biz/posts/category/exit/` |

새 분류가 필요하면 노무사님 승인 후 이 표와 `tools/build_posts.py`의 `CATEGORIES`를 함께 바꿉니다(혼자 추가하지 않습니다).

## 글 추가 절차

1. **파일 생성**: `posts_src/YYYY-MM-DD-영문슬러그.md` 형식으로 새 파일을 만듭니다.
   - 슬러그는 영문 소문자·하이픈만 사용 (예: `2026-12-22-probation-dismissal.md`)
2. **머리말 작성**: 파일 맨 위에 아래 형식으로 메타데이터를 적습니다.

   ```
   ---
   title: 글 제목
   date: 2026-12-22
   category: 분류(위 5개 중 하나만: 근로계약·채용 / 임금·수당 / 근로시간·휴가 / 4대보험 / 해고·퇴직)
   summary: 목록·카드에 쓰일 한두 문장 요약
   asof: 2026-12
   review_status: 대기
   image: 영문슬러그.jpg
   image_alt: 그림 설명(대체 텍스트)
   ---
   ```

   - `review_status`는 작성 직후에는 반드시 `대기`로 둡니다. `통과`로 바꾸는 것은 검수자(팀장)만 합니다.
   - `image`·`image_alt`는 **선택 항목**입니다. 대표 그림이 없는 글은 두 줄 다 생략해도 되고, 지금처럼 그림 없이 빌드됩니다(빌드 실패 아님).
3. **본문 작성**: 머리말 아래에 마크다운으로 본문을 씁니다.
   - `## 소제목`, `- 목록`, `- [ ] 체크리스트`, `1. 2. 3.` 순서목록을 지원합니다.
   - 글 끝에는 반드시 아래 두 블록을 HTML 그대로 넣습니다(기존 가이드 5편과 동일한 디자인).
     ```html
     <div class="source-box">
     <h3>근거 법령·공식 출처</h3>
     <ul>
     <li>조문명 — <a href="..." target="_blank" rel="noopener">국가법령정보센터</a></li>
     </ul>
     </div>

     <p><span class="need-check">확인 필요</span> ...(사안별로 달라질 수 있는 부분)</p>
     ```
   - 근거 법령 링크는 law.go.kr(국가법령정보센터)·고용노동부 등 공식 출처만 사용합니다. 확실하지 않은 내용은 "확인 필요"로 표시하고 단정하지 않습니다.
   - 실명·연락처·의뢰인 사례는 쓰지 않습니다.
4. **미리보기 확인**: `python3 tools/build_posts.py --preview` 를 실행하면 `대기` 상태 글도 포함해 `preview/biz/` 아래에 빌드됩니다. 이 폴더는 git에 커밋하지 않습니다(결과만 로컬 확인용).
5. **검수**: 검수 담당자가 법령 원문 대조, 빌드 결과(목록·글 페이지·메뉴·홈 최신글·sitemap) 확인을 거칩니다.
6. **상태 변경**: 검수를 통과한 글만 머리말의 `review_status: 대기`를 `review_status: 통과`로 바꿉니다.
7. **정식 빌드**: `python3 tools/build_posts.py` 를 실행합니다. `통과` 상태인 글만 `biz/posts/<슬러그>/`로 생성되고, 목록(`biz/posts/index.html`)·홈 최신글 3개·`biz/sitemap.xml`이 함께 갱신됩니다. `대기` 상태 글은 정식 빌드에 포함되지 않습니다.
8. **커밋**: 변경된 파일을 로컬 커밋합니다. `git push`·GitHub Pages 반영은 사람(노무사님) 승인 후 별도 절차로 진행합니다(자동 작업에서는 하지 않습니다).

## 대표 그림 절차 (선택)

글마다 대표 그림을 붙일 수 있습니다. 그림 생성 자체는 이 폴더 작업이 아니고(그림 생성 담당 봇), 여기서는 **그림을 사이트에 쓸 수 있게 다듬어 붙이는 절차**만 다룹니다.

1. **그림 생성**: 그림 생성 담당(astra_bot)이 원본 이미지(PNG 등)를 만듭니다.
2. **변환**: `tools/prep_image.sh <원본.png> <영문슬러그>` 를 실행합니다.
   - macOS 기본 `sips`만 사용해 가로 1600px · 3:2 비율로 가운데 자르기 · JPEG(품질 80)로 줄여 `biz/posts/images/<영문슬러그>.jpg` 에 저장합니다.
   - 실행하면 결과 용량을 화면에 출력합니다(목표 400KB 이하). 400KB를 넘으면 경고가 뜹니다.
   - 예: `tools/prep_image.sh ~/Downloads/원본.png weekly-holiday-pay` → `biz/posts/images/weekly-holiday-pay.jpg` 생성
3. **머리말에 연결**: 글의 머리말에 아래 두 줄을 추가합니다.
   ```
   image: weekly-holiday-pay.jpg
   image_alt: 그림을 설명하는 짧은 문장
   ```
   - `image`는 파일명만 적습니다(경로 없이). 파일은 반드시 `biz/posts/images/` 안에 있어야 합니다.
   - `image_alt`를 생략하면 글 제목이 대체 텍스트로 쓰입니다.
4. **빌드 확인**: `python3 tools/build_posts.py --preview` 로 글 페이지 상단 대표 그림, 목록·분류·홈 카드의 작은 썸네일이 잘 나오는지 확인합니다.
   - `image` 파일이 없거나 머리말에 아예 없으면 그림 없이 지금처럼 빌드됩니다(경고만 출력, 빌드 실패 아님).
5. **커밋**: `biz/posts/images/<영문슬러그>.jpg` 와 글 파일을 함께 커밋합니다.

## 주의사항

- 기존 실무 가이드 5편(`biz/guides/` 아래 labor-contract, four-insurances, annual-leave, severance-pay, dismissal-procedure)의 본문은 이 작업으로 바꾸지 않습니다.
- 빌드 스크립트(`tools/build_posts.py`)는 파이썬 표준 라이브러리만 사용합니다. 외부 패키지를 추가하지 마세요.
- 글 0편이거나 전부 `대기` 상태여도 정식 빌드가 깨지지 않습니다 — 목록 페이지에 "아직 게시된 글이 없습니다. 준비 중입니다." 문구가 표시됩니다.
- 정식 빌드(`python3 tools/build_posts.py`)는 `통과` 글의 폴더를 새로 만들거나 덮어쓸 뿐, 이미 `biz/posts/<슬러그>/` 아래 생성된 폴더를 자동으로 지우지 않습니다. 글의 `review_status`를 `통과`에서 다시 `대기`로 되돌리거나 글을 삭제한 경우, 더 이상 목록에 없는 과거 글 폴더가 `biz/posts/<슬러그>/`에 남아 있지 않은지 직접 확인하고, 남아 있으면 `rm -r biz/posts/<슬러그>/`로 수동 삭제한 뒤 커밋합니다. `biz/posts/category/` 아래 분류별 모아보기 폴더(5개 고정)는 지우지 않습니다.
