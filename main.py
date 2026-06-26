import os
import sys
from datetime import datetime

from config import load_config, save_config
from recorder import Recorder
from transcriber import transcribe
from summarizer import summarize
from uploader import upload_text, get_folder_id_from_url


def setup_settings(config: dict) -> dict:
    print("\n=== 설정 ===")

    # Google Drive 폴더
    current_folder = config.get("google_drive_folder_id", "")
    if current_folder:
        print(f"현재 Google Drive 폴더 ID: {current_folder}")
        change = input("변경하려면 새 URL/ID 입력, 그냥 Enter면 유지: ").strip()
        if change:
            config["google_drive_folder_id"] = get_folder_id_from_url(change)
    else:
        folder_input = input("Google Drive 폴더 URL 또는 ID를 입력하세요: ").strip()
        config["google_drive_folder_id"] = get_folder_id_from_url(folder_input)

    # Gemini API Key
    current_key = config.get("gemini_api_key", "") or os.environ.get("GEMINI_API_KEY", "")
    if current_key:
        print(f"Gemini API Key: {'*' * (len(current_key) - 4)}{current_key[-4:]}")
        change = input("변경하려면 새 키 입력, 그냥 Enter면 유지: ").strip()
        if change:
            config["gemini_api_key"] = change
    else:
        key = input("Gemini API Key를 입력하세요 (https://aistudio.google.com/apikey): ").strip()
        config["gemini_api_key"] = key

    # Whisper 모델
    print(f"\nWhisper 모델 (현재: {config.get('whisper_model', 'small')})")
    print("  1. tiny   (빠름, 정확도 낮음)")
    print("  2. base   (보통)")
    print("  3. small  (권장)")
    print("  4. medium (느림, 정확도 높음)")
    choice = input("선택 (Enter면 유지): ").strip()
    model_map = {"1": "tiny", "2": "base", "3": "small", "4": "medium"}
    if choice in model_map:
        config["whisper_model"] = model_map[choice]

    save_config(config)
    print("설정이 저장되었습니다.\n")
    return config


def select_recording_mode(config: dict) -> str:
    last = config.get("last_recording_mode", "mic")
    print("\n=== 녹음 방식 선택 ===")
    print(f"  1. 마이크 (외부 소리){'  ← 마지막 선택' if last == 'mic' else ''}")
    print(f"  2. 시스템 오디오 (줌, 유튜브 등){'  ← 마지막 선택' if last == 'system' else ''}")
    choice = input("선택 (1/2, Enter면 마지막 선택 유지): ").strip()
    mode_map = {"1": "mic", "2": "system"}
    mode = mode_map.get(choice, last)
    config["last_recording_mode"] = mode
    save_config(config)
    return mode


def run_pipeline(config: dict, mode: str):
    # 1. 녹음
    recorder = Recorder(mode=mode)
    recorder.start()
    input("\n녹음 중... 완료하려면 Enter를 누르세요.\n")
    audio_path = recorder.stop()

    # 2. 변환
    print("\n텍스트 변환 중...")
    transcript = transcribe(
        audio_path,
        model_size=config.get("whisper_model", "small"),
        language=config.get("language", "ko"),
    )

    if not transcript.strip():
        print("변환된 텍스트가 없습니다. 종료합니다.")
        return

    # 3. 요약
    print("\nGemini로 요약 중...")
    api_key = config.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")
    summary = summarize(transcript, api_key=api_key, language=config.get("language", "ko"))

    # 4. Google Drive 업로드
    folder_id = config.get("google_drive_folder_id", "")
    if not folder_id:
        print("Google Drive 폴더 ID가 설정되지 않았습니다. 설정 메뉴에서 입력해주세요.")
        return

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    print("\nGoogle Drive에 업로드 중...")

    transcript_url = upload_text(
        transcript, f"{timestamp}_transcript.txt", folder_id
    )
    summary_url = upload_text(
        summary, f"{timestamp}_summary.txt", folder_id
    )

    print("\n=== 완료 ===")
    print(f"원본:  {transcript_url}")
    print(f"요약:  {summary_url}")

    # 임시 오디오 파일 정리
    try:
        os.remove(audio_path)
    except OSError:
        pass


def main():
    print("=== Whisper to Drive ===")
    config = load_config()

    # 최초 실행 시 필수 설정 유도
    if not config.get("google_drive_folder_id") or not config.get("gemini_api_key"):
        print("처음 실행입니다. 설정을 먼저 완료해주세요.")
        config = setup_settings(config)

    while True:
        print("\n=== 메뉴 ===")
        print("  1. 녹음 시작")
        print("  2. 설정 변경")
        print("  3. 종료")
        choice = input("선택: ").strip()

        if choice == "1":
            mode = select_recording_mode(config)
            try:
                run_pipeline(config, mode)
            except KeyboardInterrupt:
                print("\n녹음이 취소되었습니다.")
            except Exception as e:
                print(f"\n오류 발생: {e}")
        elif choice == "2":
            config = setup_settings(config)
        elif choice == "3":
            print("종료합니다.")
            sys.exit(0)
        else:
            print("1, 2, 3 중에서 선택해주세요.")


if __name__ == "__main__":
    main()
