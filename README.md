# CleanScan (스크린샷/자료 → 제출용 PDF 자동 정리)

캡처/사진으로 모아둔 이미지 폴더를 넣으면 **(1) 여백 제거(선택) → (2) 가독성 보정(대비/선명도) → (3) A4 비율로 맞춰 페이지화 → (4) PDF로 묶기**까지 자동으로 처리하는 파이썬 도구입니다.

- **원본 파일은 건드리지 않습니다.**
- 결과물은 항상 `outputs/` 아래에 생성됩니다.

---

## 1) 기능

- 폴더 내 이미지 자동 스캔 (`--recursive` 지원)
- 프리셋 3개: `note` / `slide` / `code`
  - `note` : 300dpi, (기본) 크롭 ON
  - `slide`: 200dpi, (기본) 크롭 ON
  - `code` : 200dpi, (기본) 크롭 OFF (코드 캡처는 잘못 크롭될 수 있어서)
- 자동 여백 제거(흰 배경 캡처에 특히 잘 맞음)  
- 대비/선명도 보정(가독성 향상)
- A4 비율로 통일하여 PDF 생성
- `report.csv` 생성 (원본 ↔ 결과 매핑)
- `--dry-run` 지원 (실제 변환 없이 “어떤 순서로 처리될지” 확인)

> 참고: **회전 보정/기울기(데스큐) 자동 보정은 현재 포함되어 있지 않습니다.**
> 기울어진 사진은 미리 회전/정렬해 두거나, 향후 개선 항목으로 추가하는 걸 추천합니다.

---

## 2) “그 폴더에서 PowerShell 열기”가 뭔가요?

**CleanScan 폴더(예: `D:\cleanscan`)에서 명령을 실행**해야 경로가 꼬이지 않습니다.

Windows 탐색기에서 CleanScan 폴더를 연 상태로:

- 주소창(경로 표시되는 곳)을 클릭하고 `powershell` 입력 → Enter
- 또는 **Shift + 우클릭** → “여기에서 PowerShell 창 열기”(Windows 버전에 따라 문구 다름)

열린 창에 `PS D:\cleanscan>` 처럼 보이면 OK입니다.

---

## 3) 설치

### ✅ 권장: 가상환경(venv) 사용

프로젝트마다 패키지 버전을 분리해 주는 “안전장치”입니다. **다른 프로젝트에서도 해도 되고, 안 해도 됩니다.**
(협업/배포 관점에서는 venv가 흔한 방식이에요.)

```powershell
python -m venv .venv
```

#### PowerShell에서 `activate`가 막힐 때 (지금 겪은 오류)
PowerShell 보안 정책 때문에 `Activate.ps1` 실행이 막힐 수 있습니다.

**해결 1) (가장 흔한 방법)** 현재 사용자 범위만 허용:
```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```
그 다음 다시:
```powershell
.\.venv\Scripts\activate
```

**해결 2) 정책 변경 없이 우회(추천)**: 활성화(activate) 없이 venv의 파이썬을 직접 실행
```powershell
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python src\cleanscan.py --in "screenshots\samples_raw" --preset slide
```

### (간단) venv 없이 설치
정말 간단하게 하려면 아래처럼도 가능합니다. (단, 다른 프로젝트와 패키지 충돌이 날 수 있음)
```powershell
pip install -r requirements.txt
```

---

## 4) 실행

### 빠른 실행 (샘플 폴더)
```powershell
python src\cleanscan.py --in "screenshots\samples_raw" --preset slide
```

### 자주 쓰는 예시
```powershell
# 1) 강의 노트/필기 캡처
python src\cleanscan.py --in "D:\\Screenshots\\notes" --preset note --course "오픈소스프로그래밍" --topic "기말정리"

# 2) 슬라이드 캡처
python src\cleanscan.py --in "D:\\captures\\slides" --preset slide

# 3) 코드 캡처(가독성 유지)
python src\cleanscan.py --in "D:\\captures\\code" --preset code

# 4) 실제 변환 없이 “처리 순서/대상”만 확인
python src\cleanscan.py --in "D:\\Screenshots" --preset slide --dry-run
```

> **중요:** 예전처럼 `python src/main.py run ...` 같은 형태는 이 프로젝트에 없습니다.
> 실행 파일은 **`src/cleanscan.py` 하나**이고, 필수 인자는 **`--in`** 입니다.

---

## 5) 사진 배치(페이지 순서) — 지금 기준으로 가능해요?

가능합니다. 다만 **현재 버전의 정렬 기준은 “파일명(알파벳/숫자) 오름차순”**입니다.

- 즉, 입력 폴더의 파일을 **이름으로 정렬해서** 1페이지, 2페이지…로 넣습니다.
- Windows “수정한 날짜” 순서/촬영 시간(EXIF) 순서는 **기본으로 쓰지 않습니다.**

### 원하는 순서로 만들고 싶다면
가장 확실한 방법은 **파일명에 번호를 붙이는 것**입니다.

예)
- `001_intro.png`
- `002_menu.png`
- `003_result.png`

또는 기본 스크린샷 이름이 `화면 캡처 2025-11-11 233715.png` 처럼 날짜가 들어가면,
대부분의 경우 자동으로 시간순 정렬이 됩니다.

### 순서가 맞는지 미리 확인하기
```powershell
python src\cleanscan.py --in "D:\\cleanscan\\screenshots" --preset slide --dry-run
```
그리고 생성된 `outputs/report.csv`에서 **처리 순서(원본 → 0001.png 매핑)** 를 확인하면 됩니다.

---

## 6) 옵션 요약

- `--in` : 입력 폴더 (필수)
- `--out` : 출력 폴더 (기본: `outputs`)
- `--preset {note,slide,code}` : 프리셋
- `--recursive` : 하위 폴더까지 포함
- `--crop` / `--no-crop` : 여백 제거 ON/OFF
- `--watermark` / `--no-watermark` : 워터마크 ON/OFF
- `--dpi` : PDF 해상도
- `--pad`, `--margin` : 페이지 여백/패딩
- `--course`, `--topic`, `--date` : 워터마크 내용
- `--max-pages` : 최대 몇 장까지만 처리
- `--dry-run` : 실제 변환 없이 대상/순서만 출력

전체 도움말:
```powershell
python src\cleanscan.py -h
```

---

## 7) 한국어 글씨가 깨질 때(워터마크)

워터마크에 한글이 네모로 나오면 Windows 폰트 경로를 지정하세요:

```powershell
python src\cleanscan.py --in "D:\\Screenshots" --preset slide --font "C:\\Windows\\Fonts\\malgun.ttf" --course "데이터통신"
```

---

## 8) 출력물

- `outputs/processed/` : 변환된 이미지(페이지 순서대로 `0001.png`, `0002.png`, ...)
- `outputs/output.pdf` : 제출용 PDF
- `outputs/report.csv` : 변환 리포트(원본 ↔ 결과)

---

## 9) screenshots 폴더 안내

- `screenshots/samples_raw/` : 테스트용 원본 이미지(형태가 섞여 있어도 OK)
- `screenshots/docs/` : 보고서/README용 결과 캡처(직접 추가해 사용)

