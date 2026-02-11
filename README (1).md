# 📧 Gmail + Claude Code 이메일 에이전트

Gmail로 이메일을 보내면 PC의 Claude Code가 자동 실행되어 결과를 회신하는 에이전트입니다.

---

## 🔧 사전 준비 (5분)

### 1단계: Gmail 앱 비밀번호 생성

> ⚠️ 일반 Gmail 비밀번호가 아닌 **앱 비밀번호**가 필요합니다.

1. [Google 계정 관리](https://myaccount.google.com) 접속
2. **보안** → **2단계 인증** 활성화 (이미 되어있으면 스킵)
3. **보안** → **앱 비밀번호** 클릭
4. 앱 이름: `Claude Agent` 입력 → **만들기**
5. 생성된 16자리 비밀번호 복사 (예: `abcd efgh ijkl mnop`)

### 2단계: Gmail IMAP 활성화

1. Gmail → ⚙️ 설정 → **모든 설정 보기**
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

## 🚀 설치 및 실행

### 1. 설정 파일 생성

`config.example.json`을 복사하여 `config.json`을 만듭니다:

```bash
copy config.example.json config.json
```

`config.json`을 편집합니다:

```json
{
  "email": "gmail@gmail.com",          ← 본인 Gmail 주소
  "app_password": "xxxx xxxx xxxx xxxx", ← 1단계에서 생성한 앱 비밀번호

  "check_interval": 30,                 ← 이메일 확인 간격(초)
  "trigger_tag": "[claude]",             ← 이메일 제목 트리거 태그
  "claude_command": "claude",            ← Claude Code CLI 경로
  "claude_timeout": 300,                 ← 최대 실행 시간(초)

  "allowed_senders": [                   ← 허용할 발신자 (빈 배열 = 모두 허용)
    "gmail@gmail.com",
    "team@nepes.co.kr"
  ]
}
```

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

- **받는 사람:** woogi@gmail.com (본인)
- **제목:** `[claude] 파이썬으로 피보나치 함수 만들어줘`
- **본문:** `재귀와 반복문 두 가지 방식으로 구현하고 성능 비교해줘`

30초 이내에 Claude Code가 실행되고 결과가 회신됩니다.

---

## 📋 사용법

### 이메일 제목 태그

| 태그 | 설명 | 예시 |
|------|------|------|
| `[claude]` | 일반 질문/요청 | `[claude] AWS Lambda 비용 최적화 방법` |
| `[claude:code]` | 코드 생성 | `[claude:code] REST API 서버 만들기` |
| `[claude:review]` | 코드 리뷰 | `[claude:review] 이 코드 검토해줘` |
| `[claude:explain]` | 설명 요청 | `[claude:explain] Docker 네트워크` |
| `[claude:fix]` | 버그 수정 | `[claude:fix] 이 에러 고쳐줘` |

### 사용 예시

**코드 생성 요청:**
```
제목: [claude:code] Snowflake 쿼리 최적화
본문: 
아래 쿼리가 너무 느립니다. 최적화해주세요.

SELECT * FROM production.defects 
WHERE created_at > '2024-01-01'
AND line_id IN (SELECT id FROM lines WHERE active = true)
ORDER BY created_at DESC
```

**코드 리뷰 요청:**
```
제목: [claude:review] Lambda 핸들러 리뷰
본문:
exports.handler = async (event) => {
  const data = JSON.parse(event.body);
  const result = await db.query(`SELECT * FROM users WHERE id = '${data.id}'`);
  return { statusCode: 200, body: JSON.stringify(result) };
};
```

---

## ⚙️ Windows 부팅 시 자동 시작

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

## 🔒 보안 권장사항

1. **앱 비밀번호 사용** - 절대 일반 비밀번호를 config.json에 넣지 마세요
2. **allowed_senders 설정** - 허용된 발신자만 처리되도록 제한
3. **config.json을 .gitignore에 추가** - 비밀번호가 유출되지 않도록
4. **트리거 태그 변경** - 기본 `[claude]` 대신 고유한 태그 사용 가능

---

## 📁 파일 구조

```
gmail-claude-agent/
├── claude_email_agent.py   ← 메인 에이전트 스크립트
├── config.example.json     ← 설정 예시 (이것을 복사하여 config.json 생성)
├── config.json             ← 실제 설정 (직접 생성)
├── start_agent.bat         ← Windows 실행 배치파일
├── README.md               ← 이 문서
└── logs/                   ← 로그 파일 (자동 생성)
    └── agent_YYYYMMDD.log
```

---

## ❓ 문제 해결

| 증상 | 해결 방법 |
|------|-----------|
| IMAP 로그인 실패 | 앱 비밀번호 확인, IMAP 활성화 확인 |
| Claude Code not found | `claude --version` 확인, PATH에 추가 |
| 이메일이 감지 안 됨 | 제목에 `[claude]` 태그 포함 확인 |
| 회신이 안 옴 | `allowed_senders`에 발신자 등록 확인 |
| 타임아웃 | `claude_timeout` 값 증가 |
