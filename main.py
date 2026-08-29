import math
import os
import random
import threading
import tkinter as tk
from datetime import datetime

import customtkinter as ctk

from config import load_config, save_config
from recorder import Recorder
from transcriber import transcribe
from summarizer import summarize
from uploader import upload_text, get_folder_id_from_url

ctk.set_default_color_theme("blue")

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")


def save_local(content: str, filename: str) -> str:
    """업로드 실패로 결과를 잃지 않도록 항상 로컬에 먼저 저장한다."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


class SettingsDialog(ctk.CTkToplevel):
    def __init__(self, parent, config: dict):
        super().__init__(parent)
        self.title("설정")
        self.geometry("500x440")
        self.resizable(False, False)
        self.grab_set()
        self.result = None

        self._config = config.copy()
        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(self, text="설정", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(20, 16))

        form = ctk.CTkFrame(self)
        form.pack(fill="x", padx=24)

        # Gemini API Key
        ctk.CTkLabel(form, text="Gemini API Key", anchor="w").pack(fill="x", padx=16, pady=(14, 2))
        key_row = ctk.CTkFrame(form, fg_color="transparent")
        key_row.pack(fill="x", padx=16, pady=(0, 10))
        self._api_key_var = ctk.StringVar(value=self._config.get("gemini_api_key", ""))
        self._api_key_entry = ctk.CTkEntry(key_row, textvariable=self._api_key_var, show="*", placeholder_text="AI Studio에서 발급받은 키를 입력하세요")
        self._api_key_entry.pack(side="left", fill="x", expand=True)
        self._show_key = False
        ctk.CTkButton(key_row, text="보기", width=56, command=self._toggle_key_visibility).pack(side="left", padx=(8, 0))

        # Google Drive folder
        ctk.CTkLabel(form, text="Google Drive 폴더 URL 또는 ID", anchor="w").pack(fill="x", padx=16, pady=(0, 2))
        self._folder_var = ctk.StringVar(value=self._config.get("google_drive_folder_id", ""))
        ctk.CTkEntry(form, textvariable=self._folder_var, placeholder_text="URL 또는 폴더 ID를 붙여넣으세요").pack(fill="x", padx=16, pady=(0, 4))
        ctk.CTkLabel(form,
                     text="Drive에서 저장할 폴더를 열고 주소창 URL을 그대로 붙여넣으세요.\n예) https://drive.google.com/drive/folders/1ABC...xyz",
                     anchor="w", text_color="gray55", font=ctk.CTkFont(size=11)).pack(fill="x", padx=16, pady=(0, 10))

        # Whisper model
        ctk.CTkLabel(form, text="Whisper 모델", anchor="w").pack(fill="x", padx=16, pady=(0, 2))
        self._model_var = ctk.StringVar(value=self._config.get("whisper_model", "small"))
        ctk.CTkOptionMenu(form, values=["tiny (빠름)", "base", "small (권장)", "medium (정확)"],
                          variable=self._model_var,
                          command=self._on_model_change).pack(anchor="w", padx=16, pady=(0, 10))

        # Normalize option menu display to match stored value
        display = {"tiny": "tiny (빠름)", "base": "base", "small": "small (권장)", "medium": "medium (정확)"}
        self._model_var.set(display.get(self._config.get("whisper_model", "small"), "small (권장)"))

        # Theme
        ctk.CTkLabel(form, text="테마", anchor="w").pack(fill="x", padx=16, pady=(0, 2))
        self._theme_var = ctk.StringVar(value="다크" if self._config.get("theme", "dark") == "dark" else "라이트")
        ctk.CTkSegmentedButton(form, values=["다크", "라이트"], variable=self._theme_var).pack(anchor="w", padx=16, pady=(0, 14))

        # Buttons
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=24, pady=(12, 20))
        ctk.CTkButton(btn_row, text="취소", width=90, fg_color="gray35", hover_color="gray25", command=self.destroy).pack(side="right", padx=(8, 0))
        ctk.CTkButton(btn_row, text="저장", width=90, command=self._save).pack(side="right")

    def _toggle_key_visibility(self):
        self._show_key = not self._show_key
        self._api_key_entry.configure(show="" if self._show_key else "*")

    def _on_model_change(self, value: str):
        self._model_var.set(value)

    def _save(self):
        raw_model = self._model_var.get().split(" ")[0]
        self._config["gemini_api_key"] = self._api_key_var.get().strip()
        self._config["google_drive_folder_id"] = get_folder_id_from_url(self._folder_var.get().strip())
        self._config["whisper_model"] = raw_model
        self._config["theme"] = "dark" if self._theme_var.get() == "다크" else "light"
        save_config(self._config)
        self.result = self._config
        self.destroy()


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Whisper to Drive")
        self.resizable(False, False)
        w, h = 520, 700
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

        self._config = load_config()
        self._recorder: Recorder | None = None
        self._recording = False
        self._meter_phases = [random.uniform(0, math.pi * 2) for _ in range(9)]

        ctk.set_appearance_mode(self._config.get("theme", "dark"))
        self._build_ui()
        self.after(100, self._meter_loop)

        if not self._config.get("google_drive_folder_id") or not self._config.get("gemini_api_key"):
            self._log("처음 실행입니다. 설정에서 Gemini API Key와 Google Drive 폴더를 입력해주세요.")
            self.after(400, self._open_settings)

    def _build_ui(self):
        # 타이틀 + 설정 버튼
        title_row = ctk.CTkFrame(self, fg_color="transparent")
        title_row.pack(fill="x", padx=24, pady=(24, 4))
        ctk.CTkLabel(title_row, text="Whisper to Drive", font=ctk.CTkFont(size=22, weight="bold")).pack(side="left")
        ctk.CTkButton(title_row, text="⚙  설정", width=80, height=32,
                      fg_color="gray30", hover_color="gray20",
                      command=self._open_settings).pack(side="right")
        ctk.CTkLabel(self, text="음성을 녹음하고 AI로 요약해 Google Drive에 저장합니다", text_color="gray60").pack(pady=(0, 18))

        # Recording mode
        mode_frame = ctk.CTkFrame(self)
        mode_frame.pack(fill="x", padx=24, pady=(0, 14))
        ctk.CTkLabel(mode_frame, text="녹음 방식", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=16, pady=(12, 6))
        self._mode_var = ctk.StringVar(value=self._config.get("last_recording_mode", "mic"))
        ctk.CTkRadioButton(mode_frame, text="마이크  (내 목소리, 오프라인 회의)", variable=self._mode_var, value="mic").pack(anchor="w", padx=20, pady=3)
        ctk.CTkRadioButton(mode_frame, text="시스템 오디오  (줌, 유튜브 등 PC 소리)", variable=self._mode_var, value="system").pack(anchor="w", padx=20, pady=(3, 12))

        # Summary settings
        summary_frame = ctk.CTkFrame(self)
        summary_frame.pack(fill="x", padx=24, pady=(0, 14))
        ctk.CTkLabel(summary_frame, text="요약 설정", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=16, pady=(12, 6))

        topic_row = ctk.CTkFrame(summary_frame, fg_color="transparent")
        topic_row.pack(fill="x", padx=16, pady=(0, 8))
        ctk.CTkLabel(topic_row, text="주제", width=36, anchor="w").pack(side="left")
        self._topic_var = ctk.StringVar(value=self._config.get("summary_topic", ""))
        ctk.CTkEntry(topic_row, textvariable=self._topic_var,
                     placeholder_text="예) 팀 주간 회의, 파이썬 강의, 유튜브 영상 — 비워도 됩니다").pack(side="left", padx=(8, 0), fill="x", expand=True)

        lang_level_row = ctk.CTkFrame(summary_frame, fg_color="transparent")
        lang_level_row.pack(fill="x", padx=16, pady=(0, 12))
        ctk.CTkLabel(lang_level_row, text="언어", width=36, anchor="w").pack(side="left")
        self._lang_var = ctk.StringVar(value="한국어" if self._config.get("language", "ko") == "ko" else "English")
        ctk.CTkSegmentedButton(lang_level_row, values=["한국어", "English"],
                               variable=self._lang_var).pack(side="left", padx=(8, 0))
        ctk.CTkLabel(lang_level_row, text="수준", width=36, anchor="w").pack(side="left", padx=(16, 0))
        self._level_var = ctk.StringVar(value=self._config.get("summary_level", "보통"))
        ctk.CTkSegmentedButton(lang_level_row, values=["간결", "보통", "상세"],
                               variable=self._level_var).pack(side="left", padx=(8, 0), fill="x", expand=True)

        # Record button
        self._record_btn = ctk.CTkButton(
            self, text="녹음 시작", height=52,
            font=ctk.CTkFont(size=17, weight="bold"),
            fg_color="#2ecc71", hover_color="#27ae60",
            command=self._toggle_recording,
        )
        self._record_btn.pack(fill="x", padx=24, pady=(0, 10))

        # Equalizer meter
        meter_frame = ctk.CTkFrame(self, height=48, corner_radius=8)
        meter_frame.pack(fill="x", padx=24, pady=(0, 10))
        meter_frame.pack_propagate(False)
        self._meter_canvas = tk.Canvas(meter_frame, highlightthickness=0, bd=0)
        self._meter_canvas.pack(fill="both", expand=True, padx=6, pady=6)

        # Status log
        log_frame = ctk.CTkFrame(self)
        log_frame.pack(fill="both", expand=True, padx=24, pady=(0, 10))
        ctk.CTkLabel(log_frame, text="진행 상태", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=16, pady=(12, 4))
        self._log_box = ctk.CTkTextbox(log_frame, state="disabled", text_color="gray80", wrap="word")
        self._log_box.pack(fill="both", expand=True, padx=12, pady=(0, 12))


    def _log(self, message: str):
        self._log_box.configure(state="normal")
        self._log_box.insert("end", message + "\n")
        self._log_box.see("end")
        self._log_box.configure(state="disabled")

    def _toggle_recording(self):
        if not self._recording:
            self._start_recording()
        else:
            self._stop_recording()

    def _start_recording(self):
        mode = self._mode_var.get()
        self._config["last_recording_mode"] = mode
        self._config["summary_topic"] = self._topic_var.get().strip()
        self._config["summary_level"] = self._level_var.get()
        self._config["language"] = "ko" if self._lang_var.get() == "한국어" else "en"
        save_config(self._config)

        try:
            self._recorder = Recorder(mode=mode)
            self._recorder.start()
        except Exception as e:
            self._log(f"녹음 시작 실패: {e}")
            return

        self._recording = True
        mode_label = "시스템 오디오" if mode == "system" else "마이크"
        self._log(f"\n[{datetime.now().strftime('%H:%M:%S')}] {mode_label} 녹음 중... 완료하려면 버튼을 누르세요.")
        self._record_btn.configure(text="녹음 완료  (클릭하면 중지)", fg_color="#e74c3c", hover_color="#c0392b")

    def _stop_recording(self):
        self._recording = False
        self._record_btn.configure(state="disabled", text="처리 중...", fg_color="gray40", hover_color="gray40")
        threading.Thread(target=self._run_pipeline, daemon=True).start()

    def _run_pipeline(self):
        try:
            audio_path = self._recorder.stop()
            self.after(0, self._log, "녹음 저장 완료.")

            self.after(0, self._log, "텍스트 변환 중... (첫 실행 시 모델 다운로드로 시간이 걸릴 수 있어요)")
            transcript = transcribe(
                audio_path,
                model_size=self._config.get("whisper_model", "small"),
                language=self._config.get("language", "ko"),
            )

            if not transcript.strip():
                self.after(0, self._log, "변환된 텍스트가 없습니다. 음성이 포함된 오디오인지 확인해주세요.")
                self.after(0, self._reset_button)
                return

            self.after(0, self._log, "Gemini로 요약 중...")
            api_key = self._config.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")
            summary = summarize(
                transcript,
                api_key=api_key,
                language=self._config.get("language", "ko"),
                topic=self._config.get("summary_topic", ""),
                level=self._config.get("summary_level", "보통"),
            )

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            save_local(transcript, f"{timestamp}_transcript.txt")
            save_local(summary, f"{timestamp}_summary.md")
            self.after(0, self._log, f"로컬 저장 완료: {OUTPUT_DIR}")

            folder_id = self._config.get("google_drive_folder_id", "")
            if not folder_id:
                self.after(0, self._log, "Google Drive 폴더가 설정되지 않았습니다. 설정에서 입력해주세요.")
                self.after(0, self._reset_button)
                return

            self.after(0, self._log, "Google Drive에 업로드 중...")
            transcript_url = upload_text(transcript, f"{timestamp}_transcript.txt", folder_id)
            summary_url = upload_text(summary, f"{timestamp}_summary.md", folder_id, mimetype="text/markdown")

            self.after(0, self._log, f"완료!\n  원본: {transcript_url}\n  요약: {summary_url}")

            try:
                os.remove(audio_path)
            except OSError:
                pass

        except Exception as e:
            self.after(0, self._log, f"오류 발생: {e}")
            self.after(0, self._log, f"변환/요약 결과가 있다면 {OUTPUT_DIR} 폴더에 저장되어 있습니다.")
        finally:
            self.after(0, self._reset_button)

    def _reset_button(self):
        self._record_btn.configure(state="normal", text="녹음 시작", fg_color="#2ecc71", hover_color="#27ae60")

    def _meter_loop(self):
        level = self._recorder.current_level if (self._recording and self._recorder) else 0.0

        canvas = self._meter_canvas
        canvas.delete("all")

        is_dark = ctk.get_appearance_mode() == "Dark"
        canvas.configure(bg="#2b2b2b" if is_dark else "#dbdbdb")

        w = canvas.winfo_width()
        h = canvas.winfo_height()

        if w > 2:
            n = 9
            bar_w = max(6, (w - 20) // n - 4)
            total_w = n * (bar_w + 4) - 4
            start_x = (w - total_w) // 2

            for i in range(n):
                if self._recording:
                    self._meter_phases[i] += 0.18
                    wave = (math.sin(self._meter_phases[i]) + 1) / 2
                    bar_h = int(h * 0.12 + h * 0.82 * min(level * 5, 1.0) * (0.4 + 0.6 * wave))
                    lvl = min(level * 5, 1.0)
                    color = "#e74c3c" if lvl > 0.7 else ("#f39c12" if lvl > 0.4 else "#3b82f6")
                else:
                    bar_h = 3
                    color = "#3a3a3a" if is_dark else "#c0c0c0"

                bar_h = max(3, min(bar_h, h - 4))
                x = start_x + i * (bar_w + 4)
                y1 = (h - bar_h) // 2
                y2 = y1 + bar_h
                canvas.create_rectangle(x, y1, x + bar_w, y2, fill=color, outline="")

        self.after(50, self._meter_loop)

    def _open_settings(self):
        dialog = SettingsDialog(self, self._config)
        self.wait_window(dialog)
        if dialog.result:
            self._config = dialog.result
            ctk.set_appearance_mode(self._config.get("theme", "dark"))
            self._log("설정이 저장되었습니다.")


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
