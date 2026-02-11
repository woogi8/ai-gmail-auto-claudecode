# Gmail + Claude Code 이메일 에이전트

Gmail로 이메일을 보내면 PC의 Claude Code가 자동 실행되어 결과를 회신하는 에이전트입니다.

- `[claude]` 모드: 텍스트 응답을 이메일로 회신
- `[claudecode]` 모드: 실제 프로젝트에서 코드를 수정/생성하고 변경 내용을 이메일로 회신

---

## 사전 준비

### 1단계: Gmail 앱 비밀번호 생성

> 일반 Gmail 비밀번호가 아닌 **앱 비밀번호**가 필요합니다.

1. [Google 계정 관리](https://myaccount.google.com) 접속
2. **보안** → **2단계 인증** 활성화 (이미 되어있으면 스킵)
3. **보안** → **앱 비밀번호** 클릭
4. 앱 이름: `Claude Agent` 입력 → **만들기**
5. 생성된 16자리 비밀번호 복사 (예: `abcd efgh ijkl mnop`)

### 2단계: Gmail IMAP 활성화

1. Gmail → 설정 → **모든 설정 보기**
2. **전달 및 POP/IMAP** 탭
3. **IMAP 사용** 선택 → 저장

### 3단계: Claude Code CLI 확인

```bash
# 설치 확인
claude --version

# 동작 확인
claude --print "안녕하세요"
```

설치가 안 되어 있다면:
```bash
npm install -g @anthropic-ai/claude-code
```

---

## 설치 및 실행

### 1. 설정 파일 생성

`config.example.json`을 복사하여 `config.json`을 만듭니다:

```bash
copy config.example.json config.json
```

`config.json`을 편집합니다:

```json
{
  "email": "your@gmail.com",
  "app_password": "abcd efgh ijkl mnop",

  "imap_server": "imap.gmail.com",
  "imap_port": 993,
  "smtp_server": "smtp.gmail.com",
  "smtp_port": 465,

  "check_interval": 30,
  "trigger_tag": "[claude]",
  "claude_command": "claude",
  "claude_timeout": 300,
  "project_dir": "D:\\your\\project\\path",

  "allowed_senders": [
    "your@gmail.com"
  ]
}
```

| 설정 | 설명 |
|------|------|
| `email` | Gmail 주소 |
| `app_password` | 1단계에서 생성한 앱 비밀번호 |
| `check_interval` | 이메일 확인 간격(초) |
| `trigger_tag` | 이메일 제목 트리거 태그 |
| `claude_command` | Claude Code CLI 경로 (Windows: `.cmd` 전체 경로 필요) |
| `claude_timeout` | 최대 실행 시간(초) |
| `project_dir` | `[claudecode]` 모드에서 코드를 수정할 프로젝트 디렉토리 |
| `allowed_senders` | 허용할 발신자 목록 (빈 배열 = 모두 허용) |

### 2. 에이전트 실행

```bash
python claude_email_agent.py
```

또는 Windows에서:
```
start_agent.bat 더블클릭
```

### 3. 테스트

본인 Gmail에서 본인에게 이메일을 보냅니다:

- **받는 사람:** your@gmail.com (본인)
- **제목:** `[claude] 파이썬으로 피보나치 함수 만들어줘`
- **본문:** `재귀와 반복문 두 가지 방식으로 구현하고 성능 비교해줘`

30초 이내에 Claude Code가 실행되고 결과가 회신됩니다.

---

## 사용법

### 이메일 제목 태그

| 태그 | 설명 | 예시 |
|------|------|------|
| `[claude]` | 일반 질문/요청 (텍스트 응답) | `[claude] AWS Lambda 비용 최적화 방법` |
| `[claude:code]` | 코드 생성 | `[claude:code] REST API 서버 만들기` |
| `[claude:review]` | 코드 리뷰 | `[claude:review] 이 코드 검토해줘` |
| `[claude:explain]` | 설명 요청 | `[claude:explain] Docker 네트워크` |
| `[claude:fix]` | 버그 수정 | `[claude:fix] 이 에러 고쳐줘` |
| `[claudecode]` | **실제 코드 수정/생성** | `[claudecode] hello.py 만들어줘` |

### [claude] 모드 - 텍스트 응답

Claude Code CLI의 `--print` 모드로 실행하여 텍스트 응답만 이메일로 회신합니다.

```
제목: [claude:code] Snowflake 쿼리 최적화
본문:
아래 쿼리가 너무 느립니다. 최적화해주세요.

SELECT * FROM production.defects
WHERE created_at > '2024-01-01'
AND line_id IN (SELECT id FROM lines WHERE active = true)
ORDER BY created_at DESC
```

### [claudecode] 모드 - 실제 코드 수정

`config.json`의 `project_dir` 디렉토리에서 Claude Code가 실제로 파일을 수정/생성합니다.
실행 후 변경된 파일 목록과 git diff를 이메일로 회신합니다.

```
제목: [claudecode] 로그인 API에 rate limiting 추가해줘
본문:
express 서버의 /api/login 엔드포인트에
IP당 5분에 10회 제한하는 rate limiting을 추가해줘.
express-rate-limit 패키지를 사용해.
```

> **팁:** 이메일 제목/본문에 구체적으로 무엇을 어떻게 변경할지 작성하면 더 정확하게 동작합니다.

---

## Windows 부팅 시 자동 시작

### 방법 1: 시작 프로그램 등록 (가장 간단)

1. `Win + R` → `shell:startup` 입력
2. 열린 폴더에 `start_agent.bat`의 바로가기 생성

### 방법 2: 작업 스케줄러 (백그라운드 실행)

1. `Win + R` → `taskschd.msc`
2. **작업 만들기** 클릭
3. **일반** 탭: 이름 `Claude Email Agent`, "가장 높은 수준의 권한으로 실행" 체크
4. **트리거** 탭: 새로 만들기 → "시작할 때" 선택
5. **동작** 탭: 새로 만들기 → `python` / 인수: `claude_email_agent.py` / 시작 위치: 프로젝트 폴더
6. **설정** 탭: "작업이 이미 실행 중이면 새 인스턴스 시작 안 함" 선택

---

## 보안 권장사항

1. **앱 비밀번호 사용** - 절대 일반 비밀번호를 config.json에 넣지 마세요
2. **allowed_senders 설정** - 허용된 발신자만 처리되도록 제한
3. **config.json을 .gitignore에 추가** - 비밀번호가 유출되지 않도록
4. **트리거 태그 변경** - 기본 `[claude]` 대신 고유한 태그 사용 가능

---

## 파일 구조

```
ai-gmail-auto-claudecode/
├── claude_email_agent.py   ← 메인 에이전트 스크립트
├── config.example.json     ← 설정 예시 (이것을 복사하여 config.json 생성)
├── config.json             ← 실제 설정 (직접 생성, git 제외)
├── start_agent.bat         ← Windows 실행 배치파일
├── README.md               ← 이 문서
└── logs/                   ← 로그 파일 (자동 생성)
    └── agent_YYYYMMDD.log
```

---

## 문제 해결

| 증상 | 해결 방법 |
|------|-----------|
| IMAP 로그인 실패 | 앱 비밀번호 확인, IMAP 활성화 확인 |
| Claude Code not found | `claude --version` 확인, Windows는 `.cmd` 전체 경로 사용 |
| 이메일이 감지 안 됨 | 제목에 `[claude]` 또는 `[claudecode]` 태그 포함 확인 |
| 회신이 안 옴 | `allowed_senders`에 발신자 등록 확인 |
| 타임아웃 | `claude_timeout` 값 증가 |
| [claudecode] 질문만 함 | 이메일에 구체적인 요청을 작성 (무엇을 어떻게 변경할지 명시) |
| unknown-8bit 인코딩 에러 | `python -X utf8`로 실행 |
