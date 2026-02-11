#!/usr/bin/env python3
"""
Gmail + Claude Code 이메일 에이전트
===================================
Gmail로 이메일을 보내면 PC의 Claude Code CLI가 자동 실행되고 결과를 회신합니다.

사용법:
  1. config.json 설정
  2. python claude_email_agent.py 실행
  3. 제목에 [claude] 포함한 이메일 전송
"""

import imaplib
import email
import subprocess
import smtplib
import time
import json
import logging
import os
import sys
import re
import codecs

# unknown-8bit 인코딩을 utf-8로 매핑 (Gmail 등에서 발생하는 인코딩 문제 해결)
try:
    codecs.lookup("unknown-8bit")
except LookupError:
    codecs.register(lambda name: codecs.lookup("utf-8") if name in ("unknown-8bit", "unknown_8bit") else None)
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.header import decode_header
from pathlib import Path

# ─── 로깅 설정 ───────────────────────────────────────────
LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / f"agent_{datetime.now():%Y%m%d}.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("claude-agent")


# ─── 설정 로드 ───────────────────────────────────────────
def load_config():
    config_path = Path(__file__).parent / "config.json"
    if not config_path.exists():
        logger.error("❌ config.json 파일이 없습니다. config.example.json을 복사하여 생성하세요.")
        sys.exit(1)
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


# ─── 이메일 제목 디코딩 ──────────────────────────────────
def decode_subject(subject):
    if subject is None:
        return ""
    decoded_parts = decode_header(subject)
    result = []
    for part, charset in decoded_parts:
        if isinstance(part, bytes):
            result.append(part.decode(charset or "utf-8", errors="ignore"))
        else:
            result.append(part)
    return "".join(result)


# ─── 이메일 본문 추출 ────────────────────────────────────
def extract_body(msg):
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get("Content-Disposition", ""))
            if content_type == "text/plain" and "attachment" not in content_disposition:
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset() or "utf-8"
                    if charset.lower() in ("unknown-8bit", "x-unknown"):
                        charset = "utf-8"
                    body = payload.decode(charset, errors="ignore")
                    break
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            if charset.lower() in ("unknown-8bit", "x-unknown"):
                charset = "utf-8"
            body = payload.decode(charset, errors="ignore")
    return body.strip()


# ─── 명령어 파싱 ─────────────────────────────────────────
def parse_command(subject, body):
    """
    이메일 제목에서 모드를 파싱합니다.

    제목 형식:
      [claude] 일반 질문/요청         → 텍스트 응답만 회신
      [claude:code] 코드 생성 요청
      [claude:review] 코드 리뷰 모드
      [claude:explain] 설명 모드
      [claude:fix] 버그 수정 모드
      [claudecode] 코드 수정 요청      → 실제 프로젝트에서 코드 수정 후 변경 내용 회신
    """
    subject_lower = subject.lower()

    # [claudecode] 태그 확인 (먼저 체크 - [claude]보다 긴 매칭 우선)
    if "[claudecode]" in subject_lower:
        task = re.sub(r"\[claudecode\]\s*", "", subject, flags=re.IGNORECASE).strip()
        if task and body:
            prompt = f"{task}\n\n{body}"
        else:
            prompt = task or body or "요청 내용이 없습니다."
        return "claudecode", task, prompt

    # [claude] 또는 [claude:xxx] 태그 확인
    mode_match = re.search(r"\[claude(?::(\w+))?\]", subject_lower)
    mode = mode_match.group(1) if mode_match and mode_match.group(1) else "general"

    # 제목에서 태그 제거한 나머지를 task로
    task = re.sub(r"\[claude(?::\w+)?\]\s*", "", subject, flags=re.IGNORECASE).strip()

    # 본문이 없으면 제목의 task를 본문 대신 사용
    effective_body = body if body else task

    # 모드별 프롬프트 구성
    prompts = {
        "general": effective_body,
        "code": f"다음 요청에 대해 코드를 작성해주세요.\n\n요청: {task}\n\n상세 내용:\n{effective_body}",
        "review": f"다음 코드를 리뷰해주세요. 버그, 성능, 보안 관점에서 분석하고 개선안을 제시해주세요.\n\n{effective_body}",
        "explain": f"다음 내용을 쉽게 설명해주세요.\n\n{effective_body}",
        "fix": f"다음 코드의 버그를 찾아 수정해주세요.\n\n{effective_body}",
    }

    prompt = prompts.get(mode, effective_body)
    if not prompt or not prompt.strip():
        prompt = "요청 내용이 없습니다."
    return mode, task, prompt


# ─── Claude Code 실행 ────────────────────────────────────
def run_claude_code(prompt, config):
    """PC에 설치된 Claude Code CLI를 실행합니다."""
    timeout = config.get("claude_timeout", 300)
    claude_cmd = config.get("claude_command", "claude")
    
    logger.info(f"⚡ Claude Code 실행 중... (타임아웃: {timeout}초)")

    # 프롬프트에 강제 실행 지시 추가 (간결하게)
    force_prompt = f"{prompt}. 질문하지 말고 바로 답변해."

    try:
        result = subprocess.run(
            [claude_cmd, "--print", force_prompt],
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="ignore",
        )
        
        output = result.stdout.strip()
        
        if result.returncode != 0:
            error_msg = result.stderr.strip()
            logger.warning(f"⚠️ Claude Code 경고: {error_msg}")
            if not output:
                output = f"[Claude Code 오류]\n{error_msg}"
        
        if not output:
            output = "[Claude Code에서 빈 응답이 반환되었습니다.]"
        
        return output
        
    except subprocess.TimeoutExpired:
        logger.error(f"⏰ Claude Code 타임아웃 ({timeout}초)")
        return f"[타임아웃] Claude Code가 {timeout}초 내에 응답하지 않았습니다."
    except FileNotFoundError:
        logger.error("❌ Claude Code CLI를 찾을 수 없습니다. 설치를 확인하세요.")
        return "[오류] Claude Code CLI가 설치되지 않았거나 PATH에 없습니다."
    except Exception as e:
        logger.error(f"❌ Claude Code 실행 오류: {e}")
        return f"[오류] {str(e)}"


# ─── Claude Code 실제 코드 수정 실행 ─────────────────────
def run_claude_code_interactive(prompt, config):
    """프로젝트 디렉토리에서 Claude Code를 실행하여 실제 코드를 수정합니다."""
    timeout = config.get("claude_timeout", 300)
    claude_cmd = config.get("claude_command", "claude")
    project_dir = config.get("project_dir")

    if not project_dir or not Path(project_dir).is_dir():
        return "[오류] config.json의 project_dir이 설정되지 않았거나 존재하지 않는 디렉토리입니다."

    logger.info(f"🔨 Claude Code 코드 수정 모드 실행 중... (프로젝트: {project_dir})")

    # git diff 전 상태 저장 (git 저장소인 경우)
    pre_diff = ""
    try:
        pre_result = subprocess.run(
            ["git", "status", "--porcelain"],
            capture_output=True, text=True, cwd=project_dir,
            encoding="utf-8", errors="ignore",
        )
        pre_diff = pre_result.stdout.strip()
    except Exception:
        pass

    # 프롬프트에 강제 실행 지시 추가 (간결하게 - 길면 Claude가 혼동함)
    force_prompt = f"{prompt}. 질문하지 말고 바로 파일을 수정/생성해."

    # Claude Code 실행
    logger.debug(f"📝 프롬프트 길이: {len(force_prompt)}자")
    logger.debug(f"📝 프롬프트 내용:\n{force_prompt}")
    try:
        result = subprocess.run(
            [claude_cmd, "--dangerously-skip-permissions", "-p", force_prompt],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=project_dir,
            encoding="utf-8",
            errors="ignore",
        )

        claude_output = result.stdout.strip()
        logger.debug(f"📤 Claude stdout ({len(claude_output)}자): {claude_output[:300]}...")
        logger.debug(f"📤 Claude stderr: {result.stderr.strip()[:300]}")
        logger.debug(f"📤 Claude returncode: {result.returncode}")

        if result.returncode != 0:
            error_msg = result.stderr.strip()
            logger.warning(f"⚠️ Claude Code 경고: {error_msg}")
            if not claude_output:
                claude_output = f"[Claude Code 오류]\n{error_msg}"

        if not claude_output:
            claude_output = "[Claude Code에서 빈 응답이 반환되었습니다.]"

    except subprocess.TimeoutExpired:
        logger.error(f"⏰ Claude Code 타임아웃 ({timeout}초)")
        return f"[타임아웃] Claude Code가 {timeout}초 내에 응답하지 않았습니다."
    except FileNotFoundError:
        logger.error("❌ Claude Code CLI를 찾을 수 없습니다.")
        return "[오류] Claude Code CLI가 설치되지 않았거나 PATH에 없습니다."
    except Exception as e:
        logger.error(f"❌ Claude Code 실행 오류: {e}")
        return f"[오류] {str(e)}"

    # 변경 내용 캡처 (git diff)
    diff_output = ""
    changed_files = ""
    try:
        # 변경된 파일 목록
        status_result = subprocess.run(
            ["git", "status", "--porcelain"],
            capture_output=True, text=True, cwd=project_dir,
            encoding="utf-8", errors="ignore",
        )
        changed_files = status_result.stdout.strip()

        # 상세 diff
        diff_result = subprocess.run(
            ["git", "diff"],
            capture_output=True, text=True, cwd=project_dir,
            encoding="utf-8", errors="ignore",
        )
        diff_output = diff_result.stdout.strip()

        # 새로 생성된 파일(untracked)도 포함
        untracked_result = subprocess.run(
            ["git", "diff", "--no-index", "/dev/null", "--name-only"],
            capture_output=True, text=True, cwd=project_dir,
            encoding="utf-8", errors="ignore",
        )
    except Exception as e:
        logger.warning(f"⚠️ git diff 실행 실패: {e}")
        diff_output = "(git 저장소가 아니거나 git이 설치되지 않았습니다)"

    # 결과 조합
    sections = [f"🤖 Claude Code 실행 결과\n{'='*50}\n{claude_output}"]

    if changed_files:
        sections.append(f"\n📁 변경된 파일\n{'─'*50}\n{changed_files}")

    if diff_output:
        # diff가 너무 길면 잘라냄
        if len(diff_output) > 10000:
            diff_output = diff_output[:10000] + "\n\n... (diff가 너무 길어 10,000자에서 잘렸습니다)"
        sections.append(f"\n📝 변경 내용 (git diff)\n{'─'*50}\n{diff_output}")
    elif not changed_files:
        sections.append("\n📭 변경된 파일이 없습니다.")

    return "\n".join(sections)


# ─── 이메일 회신 ─────────────────────────────────────────
def send_reply(to_addr, subject, body, config, original_msg=None):
    """처리 결과를 이메일로 회신합니다."""
    import html as html_module
    import uuid

    msg = MIMEMultipart("alternative")
    # 회신 제목: [Claude 응답] 접두사 사용
    import re as re_module
    # 기존 Re: 또는 [Claude 응답] 접두사 제거 후 [Claude 응답] 붙이기
    clean_subject = re_module.sub(r"^(Re:\s*|\[Claude 응답\]\s*)+", "", subject, flags=re_module.IGNORECASE)
    msg["Subject"] = f"[Claude 응답] {clean_subject}"
    msg["From"] = config["email"]
    msg["To"] = to_addr

    # 이메일 스레드 연결 (In-Reply-To, References 헤더)
    if original_msg:
        original_message_id = original_msg.get("Message-ID", "")
        original_references = original_msg.get("References", "")
        if original_message_id:
            msg["In-Reply-To"] = original_message_id
            if original_references:
                msg["References"] = f"{original_references} {original_message_id}"
            else:
                msg["References"] = original_message_id

    # 고유 Message-ID 생성
    domain = config["email"].split("@")[1] if "@" in config["email"] else "localhost"
    msg["Message-ID"] = f"<claude-agent-{uuid.uuid4().hex[:12]}@{domain}>"

    # 텍스트 본문
    text_content = f"""Claude Code 응답
{'='*50}

{body}

{'='*50}
처리 시간: {datetime.now():%Y-%m-%d %H:%M:%S}
이 메일은 Claude Code 이메일 에이전트가 자동 생성했습니다.
"""

    # HTML 본문 (본문 내 특수문자 이스케이프 처리)
    escaped_body = html_module.escape(body)
    html_content = f"""
<html>
<body style="font-family: 'Segoe UI', Arial, sans-serif; max-width: 800px; margin: 0 auto; padding: 20px;">
  <div style="background: #1a1a2e; color: #e0e0e0; padding: 20px; border-radius: 8px;">
    <h2 style="color: #00d4ff; margin-top: 0;">Claude Code 응답</h2>
    <pre style="background: #16213e; padding: 16px; border-radius: 6px; overflow-x: auto;
                white-space: pre-wrap; word-wrap: break-word; font-size: 14px; line-height: 1.6;
                color: #e0e0e0; border: 1px solid #0f3460;">{escaped_body}</pre>
    <hr style="border: 1px solid #0f3460; margin: 20px 0;">
    <p style="font-size: 12px; color: #888;">
      처리 시간: {datetime.now():%Y-%m-%d %H:%M:%S}<br>
      이 메일은 Claude Code 이메일 에이전트가 자동 생성했습니다.
    </p>
  </div>
</body>
</html>
"""

    msg.attach(MIMEText(text_content, "plain", "utf-8"))
    msg.attach(MIMEText(html_content, "html", "utf-8"))

    # SMTP 전송 (최대 3회 재시도)
    max_retries = 3
    for attempt in range(1, max_retries + 1):
        try:
            with smtplib.SMTP_SSL(config["smtp_server"], config.get("smtp_port", 465)) as server:
                server.login(config["email"], config["app_password"])
                server.send_message(msg)
            logger.info(f"📤 회신 완료 → {to_addr}")
            return True
        except Exception as e:
            logger.error(f"❌ 회신 실패 (시도 {attempt}/{max_retries}): {e}")
            if attempt < max_retries:
                time.sleep(2 * attempt)  # 점진적 대기
    return False


# ─── 메인 루프 ───────────────────────────────────────────
def process_emails(config):
    """미읽은 이메일을 확인하고 처리합니다."""
    allowed_senders = [s.lower() for s in config.get("allowed_senders", [])]
    trigger_tag = config.get("trigger_tag", "[claude]").lower()
    
    try:
        mail = imaplib.IMAP4_SSL(config["imap_server"], config.get("imap_port", 993))
        mail.login(config["email"], config["app_password"])
        mail.select("inbox")
        
        # 미읽은 메일 중 제목에 "claude" 또는 "claudecode"가 포함된 것 검색
        _, msgs1 = mail.search(None, '(UNSEEN SUBJECT "[claude]")')
        _, msgs2 = mail.search(None, '(UNSEEN SUBJECT "[claudecode]")')
        id_set = set(msgs1[0].split() + msgs2[0].split())
        msg_ids = sorted(id_set)
        logger.debug(f"📬 [claude/claudecode] 미읽은 메일 수: {len(msg_ids)}")

        if not msg_ids:
            mail.logout()
            return 0
        
        processed = 0
        
        for msg_id in msg_ids:
            try:
                _, data = mail.fetch(msg_id, "(RFC822)")
                msg = email.message_from_bytes(data[0][1])
                
                sender = email.utils.parseaddr(msg["From"])[1].lower()
                subject = decode_subject(msg["Subject"])

                # 에이전트가 보낸 회신 메일 무시 (무한루프 방지)
                message_id = msg.get("Message-ID", "")
                if "claude-agent-" in message_id:
                    mail.store(msg_id, "+FLAGS", "\\Seen")
                    logger.debug(f"🔄 에이전트 회신 무시: {subject}")
                    continue

                # 트리거 태그 확인 ([claude] 또는 [claudecode])
                subject_lower_check = subject.lower()
                if trigger_tag not in subject_lower_check and "[claudecode]" not in subject_lower_check:
                    continue

                # 허용된 발신자 확인
                if allowed_senders and sender not in allowed_senders:
                    logger.warning(f"⛔ 미허용 발신자: {sender}")
                    continue
                
                logger.info(f"{'─'*50}")
                logger.info(f"📧 수신: {sender}")
                logger.info(f"📋 제목: {subject}")
                
                # 본문 추출 (빈 본문이어도 제목에 작업이 있으면 처리)
                body = extract_body(msg)
                
                # 명령어 파싱
                mode, task, prompt = parse_command(subject, body)
                logger.info(f"🔧 모드: {mode} | 작업: {task or '(본문 참조)'}")

                # 모드별 Claude Code 실행
                if mode == "claudecode":
                    result = run_claude_code_interactive(prompt, config)
                else:
                    result = run_claude_code(prompt, config)

                # 결과 회신
                send_reply(sender, subject, result, config, original_msg=msg)
                processed += 1

                # 처리 완료된 메일을 읽음 표시 (재처리 방지)
                mail.store(msg_id, "+FLAGS", "\\Seen")

            except Exception as e:
                logger.error(f"❌ 메일 처리 오류 (ID: {msg_id}): {e}")
                continue
        
        mail.logout()
        return processed
        
    except imaplib.IMAP4.error as e:
        logger.error(f"❌ IMAP 연결 오류: {e}")
        return -1
    except Exception as e:
        logger.error(f"❌ 예상치 못한 오류: {e}")
        return -1


def main():
    config = load_config()
    interval = config.get("check_interval", 30)
    
    print(r"""
    ╔══════════════════════════════════════════╗
    ║  🤖 Claude Code 이메일 에이전트 v1.0     ║
    ║  Gmail + Claude Code CLI                 ║
    ╚══════════════════════════════════════════╝
    """)
    logger.info(f"📧 계정: {config['email']}")
    logger.info(f"⏱️  체크 간격: {interval}초")
    logger.info(f"🏷️  트리거: {config.get('trigger_tag', '[claude]')}")
    logger.info(f"👥 허용 발신자: {config.get('allowed_senders', ['모든 발신자'])}")
    logger.info(f"📂 프로젝트 디렉토리: {config.get('project_dir', '(미설정)')}")
    logger.info(f"대기 중... (Ctrl+C로 종료)\n")
    
    try:
        while True:
            logger.debug("📡 이메일 확인 중...")
            count = process_emails(config)
            if count > 0:
                logger.info(f"✅ {count}건 처리 완료")
            elif count == 0:
                logger.debug("📭 새 이메일 없음")
            else:
                logger.warning(f"⚠️ 이메일 확인 실패 (code: {count})")
            time.sleep(interval)
    except KeyboardInterrupt:
        logger.info("\n👋 에이전트를 종료합니다.")
        sys.exit(0)


if __name__ == "__main__":
    main()
