"""이미 녹음된 wav 파일을 다시 변환·요약한다.

업로드가 실패해서 결과를 날린 경우, 녹음부터 다시 하지 않고 재처리할 때 사용한다.

    python reprocess.py                      # 가장 최근 녹음 파일 자동 선택
    python reprocess.py path/to/file.wav     # 특정 파일 지정
    python reprocess.py --upload             # 변환 후 Drive 업로드까지 (브라우저 인증 창이 뜰 수 있음)
"""

import argparse
import glob
import os
import sys
import tempfile
from datetime import datetime

from config import load_config
from transcriber import transcribe
from summarizer import summarize

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")


def find_latest_recording() -> str:
    pattern = os.path.join(tempfile.gettempdir(), "recording_*.wav")
    files = glob.glob(pattern)
    if not files:
        raise FileNotFoundError(f"녹음 파일을 찾을 수 없습니다: {pattern}")
    return max(files, key=os.path.getmtime)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("audio", nargs="?", help="wav 파일 경로 (생략 시 최근 녹음 자동 선택)")
    parser.add_argument("--upload", action="store_true", help="Google Drive 업로드까지 진행")
    args = parser.parse_args()

    config = load_config()
    audio_path = args.audio or find_latest_recording()

    size_mb = os.path.getsize(audio_path) / 1024 / 1024
    print(f"대상 파일: {audio_path} ({size_mb:.1f}MB)")

    print(f"\n텍스트 변환 중... (모델: {config.get('whisper_model', 'small')})")
    transcript = transcribe(
        audio_path,
        model_size=config.get("whisper_model", "small"),
        language=config.get("language", "ko"),
    )

    if not transcript.strip():
        print("변환된 텍스트가 없습니다.")
        sys.exit(1)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    stamp = os.path.splitext(os.path.basename(audio_path))[0].replace("recording_", "")
    transcript_path = os.path.join(OUTPUT_DIR, f"{stamp}_transcript.txt")
    with open(transcript_path, "w", encoding="utf-8") as f:
        f.write(transcript)
    print(f"\n원본 저장: {transcript_path} ({len(transcript)}자)")

    print("\nGemini로 요약 중...")
    api_key = config.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")
    summary = summarize(
        transcript,
        api_key=api_key,
        language=config.get("language", "ko"),
        topic=config.get("summary_topic", ""),
        level=config.get("summary_level", "보통"),
    )

    summary_path = os.path.join(OUTPUT_DIR, f"{stamp}_summary.md")
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write(summary)
    print(f"요약 저장: {summary_path}")

    if not args.upload:
        print("\n완료. Drive 업로드까지 하려면 --upload 옵션을 붙여 다시 실행하세요.")
        return

    folder_id = config.get("google_drive_folder_id", "")
    if not folder_id:
        print("Google Drive 폴더가 설정되지 않았습니다.")
        sys.exit(1)

    from uploader import upload_text

    print("\nGoogle Drive에 업로드 중... (인증이 만료됐다면 브라우저 창이 열립니다)")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    transcript_url = upload_text(transcript, f"{timestamp}_transcript.txt", folder_id)
    summary_url = upload_text(summary, f"{timestamp}_summary.md", folder_id, mimetype="text/markdown")
    print(f"완료!\n  원본: {transcript_url}\n  요약: {summary_url}")


if __name__ == "__main__":
    main()
