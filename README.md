# Whisper to Drive

음성을 녹음해서 텍스트로 변환하고, AI로 요약한 뒤 Google Drive에 자동 업로드하는 Windows 데스크톱 앱입니다.

회의, 강의, 유튜브 영상 등을 자동으로 기록·정리하는 용도로 사용할 수 있습니다.

## 기능

- **마이크 녹음**: 외부 소리(내 목소리, 오프라인 회의 등) 녹음
- **시스템 오디오 녹음**: PC 내부 소리(줌, 구글 밋, 유튜브 등) 녹음 (Windows WASAPI)
- **음성 → 텍스트 변환**: [faster-whisper](https://github.com/SYSTRAN/faster-whisper)로 로컬 변환 (tiny / base / small / medium)
- **AI 요약**: Gemini 2.5 Flash로 핵심 내용을 bullet point 형식으로 요약
  - 요약 주제 직접 입력 (선택 사항)
  - 출력 언어 선택: 한국어 / 영어
  - 요약 수준 선택: 간결 / 보통 / 상세
- **Google Drive 업로드**: 원본 전사본 + 요약본 두 파일을 지정 폴더에 자동 저장
- **이퀄라이저**: 녹음 중 실시간 음량 시각화
- **다크 / 라이트 테마** 선택 가능

---

## 사용자용 — .exe로 실행하기

### 1단계: 파일 준비

배포된 zip 파일을 받아 압축을 풀면 다음 두 파일이 있습니다.

```
whisper-to-drive/
├── WhisperToDrive.exe
└── credentials.json
```

두 파일을 **같은 폴더**에 두고 `WhisperToDrive.exe`를 실행합니다.

### 2단계: Gemini API Key 발급

[https://aistudio.google.com/apikey](https://aistudio.google.com/apikey) 에서 무료로 발급받습니다.

### 3단계: 처음 실행

1. `WhisperToDrive.exe` 실행
2. 화면 우측 상단 **⚙ 설정** 버튼 클릭
   - **Gemini API Key**: AI Studio에서 발급받은 키 입력
   - **Google Drive 폴더 URL**: Drive에서 파일을 저장할 폴더를 열고, 주소창 URL을 그대로 복사해서 붙여넣기
     ```
     예) https://drive.google.com/drive/folders/1BxiMVs0XRA5nF...
     ```
3. 저장 후 첫 녹음 시 브라우저가 열리면 Google 계정으로 로그인 (최초 1회)
4. 이후부터는 바로 사용 가능

> **첫 녹음 시 주의**: Whisper 모델을 인터넷에서 자동으로 다운로드합니다 (small 기준 약 250MB). 첫 변환이 느릴 수 있으며, 이후부터는 빠르게 동작합니다.

### 4단계: 사용

1. 녹음 방식 선택 (마이크 / 시스템 오디오)
2. 원하는 경우 요약 설정 입력
   - **주제**: 녹음 내용의 주제를 자유롭게 입력 (예: `팀 주간 회의`, `파이썬 강의`) — 비워도 무방
   - **언어**: 요약 출력 언어 선택 (한국어 / English)
   - **수준**: 간결 / 보통 / 상세
3. **녹음 시작** 버튼 클릭 → 이퀄라이저로 녹음 상태 확인
4. 녹음이 끝나면 **녹음 완료** 버튼 클릭
5. 자동으로 변환 → 요약 → Drive 업로드
6. 완료 후 Drive 파일 링크가 화면에 표시됨

### 출력 파일

| 파일명 | 내용 |
|---|---|
| `YYYYMMDD_HHMMSS_transcript.txt` | 음성 원본 전사 텍스트 |
| `YYYYMMDD_HHMMSS_summary.md` | Gemini AI 요약본 (Markdown) |

두 파일은 Google Drive 업로드 전에 **로컬 `output/` 폴더에 먼저 저장**됩니다. 업로드가 실패해도 결과가 남습니다.

---

## 개발자용 — 소스에서 실행하기

### 요구사항

- Python 3.10+
- Windows (시스템 오디오 녹음은 WASAPI 의존)

### 설치

```bash
python -m pip install -r requirements.txt
```

> PowerShell에서 `pip`이 인식되지 않을 경우 `python -m pip`을 사용하세요.

### 사전 준비

#### 1. Gemini API Key 발급

[https://aistudio.google.com/apikey](https://aistudio.google.com/apikey) 에서 무료로 발급받을 수 있습니다.

#### 2. Google Drive API 설정

1. [Google Cloud Console](https://console.cloud.google.com/)에서 새 프로젝트 생성
2. **API 및 서비스 → 라이브러리**에서 `Google Drive API` 활성화
3. **API 및 서비스 → 사용자 인증 정보**에서 `OAuth 2.0 클라이언트 ID` 생성
   - 애플리케이션 유형: **데스크톱 앱**
4. 다운로드한 JSON 파일을 프로젝트 루트에 `credentials.json`으로 저장
5. **OAuth 동의 화면 → 테스트 사용자**에 본인 Gmail 주소를 추가 (앱이 게시되기 전까지 필요)

### 실행

```bash
python main.py
```

### 재처리 — 업로드에 실패했을 때

녹음은 됐는데 변환·요약·업로드 중에 실패한 경우, 녹음부터 다시 하지 않고 임시 폴더의 wav 를 재처리합니다.

```bash
python reprocess.py                  # 가장 최근 녹음 파일 자동 선택
python reprocess.py path/to/file.wav # 특정 파일 지정
python reprocess.py --upload         # 변환 후 Drive 업로드까지
```

Google 인증 토큰이 만료된 경우(OAuth 동의 화면이 '테스트' 상태면 7일 후) 브라우저 인증 창이 다시 열립니다.

### .exe 빌드

```bash
python -m pip install pyinstaller
pyinstaller --onefile --windowed --name WhisperToDrive main.py
```

빌드 후 `dist/WhisperToDrive.exe`와 `credentials.json`을 함께 zip으로 묶어 배포합니다.

---

## Whisper 모델 비교

| 모델 | 속도 | 정확도 | 권장 용도 |
|---|---|---|---|
| tiny | 매우 빠름 | 낮음 | 빠른 테스트 |
| base | 빠름 | 보통 | 짧은 녹음 |
| small | 보통 | 좋음 | 일반 사용 (권장) |
| medium | 느림 | 높음 | 정확도 중요할 때 |

---

## 프로젝트 구조

```
whisper-to-drive/
├── main.py           # GUI 앱 진입점
├── recorder.py       # 마이크 / 시스템 오디오 녹음
├── transcriber.py    # Whisper 음성 변환
├── summarizer.py     # Gemini AI 요약
├── uploader.py       # Google Drive 업로드
├── reprocess.py      # 녹음 파일 재처리 (업로드 실패 시)
├── config.py         # 설정 로드/저장
├── requirements.txt
├── output/           # 변환·요약 결과 로컬 저장 (gitignore)
└── credentials.json  # Google OAuth (직접 추가 필요, 커밋 금지)
```

---

## 주의사항

- `credentials.json`과 `token.json`은 `.gitignore`에 포함되어 있습니다. 절대 커밋하지 마세요.
- 시스템 오디오 녹음은 Windows WASAPI 기반으로, macOS/Linux에서는 동작하지 않습니다.
- Gemini API 무료 플랜은 분당 요청 수 제한이 있으며, **초과 시 자동 과금되지 않고 오류가 반환**됩니다.