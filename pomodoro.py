#!/usr/bin/env python3
"""Pomodoro Timer — a clean desktop productivity tool built with tkinter."""

import tkinter as tk
from tkinter import messagebox
import threading
import time
import platform

# ── constants ──────────────────────────────────────────────────────────────

FOCUS_MINUTES = 25
SHORT_BREAK_MINUTES = 5
LONG_BREAK_MINUTES = 15
POMODOROS_BEFORE_LONG_BREAK = 4

# colours — palette from user's color swatch
# 第一个颜色 #F7E4DD (warm peach) → background
FOCUS_COLOR = "#D86552"       # tomato red from palette
BREAK_COLOR = "#C0D7C7"       # sage green from palette
LONG_BREAK_COLOR = "#DC9114"  # golden orange from palette
BG_COLOR = "#F7E4DD"          # 第一个颜色 — warm peachy pink
TEXT_COLOR = "#242913"        # dark green-black from palette
BTN_START_COLOR = "#D86552"
BTN_PAUSE_COLOR = "#DC9114"
BTN_RESET_COLOR = "#E6C0BF"   # dusty rose from palette

FONT_LARGE = ("Segoe UI", 56, "bold")
FONT_MEDIUM = ("Segoe UI", 16)
FONT_SMALL = ("Segoe UI", 12)
FONT_BUTTON = ("Segoe UI", 13, "bold")

IS_WINDOWS = platform.system() == "Windows"


# ── main application class ─────────────────────────────────────────────────

class PomodoroApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("🍅 Pomodoro Timer")
        self.root.configure(bg=BG_COLOR)
        self.root.resizable(False, False)

        # state
        self.mode: str = "focus"            # focus | short_break | long_break
        self.remaining: int = FOCUS_MINUTES * 60
        self.total_seconds: int = self.remaining
        self.running: bool = False
        self.paused: bool = False
        self.completed: int = 0             # how many pomodoros done today
        self.always_on_top: tk.BooleanVar = tk.BooleanVar(value=True)

        # after-id for cancelling scheduled ticks
        self._after_id: str | None = None

        self._build_ui()
        self._update_display()
        self._center_window()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── ui construction ─────────────────────────────────────────────────

    def _build_ui(self):
        # mode label
        self.lbl_mode = tk.Label(
            self.root, text="专注", font=FONT_MEDIUM, bg=BG_COLOR,
            fg=FOCUS_COLOR, pady=4
        )
        self.lbl_mode.pack(pady=(18, 0))

        # big timer
        self.lbl_timer = tk.Label(
            self.root, text="25:00", font=FONT_LARGE,
            bg=BG_COLOR, fg=TEXT_COLOR
        )
        self.lbl_timer.pack(pady=(6, 2))

        # progress bar (canvas based)
        self.canvas_progress = tk.Canvas(
            self.root, width=280, height=10, bg=BG_COLOR,
            highlightthickness=0
        )
        self.canvas_progress.pack(pady=(4, 10))
        self._draw_progress(1.0)

        # button frame
        btn_frame = tk.Frame(self.root, bg=BG_COLOR)
        btn_frame.pack(pady=(0, 8))

        self.btn_start = tk.Button(
            btn_frame, text="▶  开始", font=FONT_BUTTON,
            bg=BTN_START_COLOR, fg="white", activebackground="#B04A3A",
            activeforeground="white", relief="flat", padx=18, pady=6,
            cursor="hand2", command=self._start
        )
        self.btn_start.pack(side="left", padx=5)

        self.btn_pause = tk.Button(
            btn_frame, text="⏸  暂停", font=FONT_BUTTON,
            bg=BTN_PAUSE_COLOR, fg="white", activebackground="#C07A0A",
            activeforeground="white", relief="flat", padx=18, pady=6,
            cursor="hand2", command=self._pause, state="disabled"
        )
        self.btn_pause.pack(side="left", padx=5)

        self.btn_reset = tk.Button(
            btn_frame, text="↺  重置", font=FONT_BUTTON,
            bg=BTN_RESET_COLOR, fg=TEXT_COLOR, activebackground="#D0A0A5",
            activeforeground="white", relief="flat", padx=18, pady=6,
            cursor="hand2", command=self._reset
        )
        self.btn_reset.pack(side="left", padx=5)

        # session counter
        counter_frame = tk.Frame(self.root, bg=BG_COLOR)
        counter_frame.pack(pady=(2, 2))
        self.lbl_counter = tk.Label(
            counter_frame, text="🍅 × 0", font=FONT_SMALL,
            bg=BG_COLOR, fg=TEXT_COLOR
        )
        self.lbl_counter.pack()

        # always-on-top checkbox
        cb_frame = tk.Frame(self.root, bg=BG_COLOR)
        cb_frame.pack(pady=(4, 8))
        self.chk_top = tk.Checkbutton(
            cb_frame, text="置顶窗口", variable=self.always_on_top,
            font=FONT_SMALL, bg=BG_COLOR, fg=TEXT_COLOR,
            selectcolor=BG_COLOR, activebackground=BG_COLOR,
            cursor="hand2", command=self._toggle_top
        )
        self.chk_top.pack()

    # ── progress bar ────────────────────────────────────────────────────

    def _draw_progress(self, ratio: float):
        """Draw the progress bar. `ratio` is 0..1 (fraction remaining)."""
        self.canvas_progress.delete("all")
        w = 280
        h = 10
        r = 5  # corner radius
        # background track
        self.canvas_progress.create_rectangle(
            0, 0, w, h, fill="#E8D5CB", outline="", tags="track"
        )
        # filled portion
        fill_w = int(w * (1 - ratio))
        if fill_w > 0:
            color = self._accent_color()
            self.canvas_progress.create_rectangle(
                0, 0, fill_w, h, fill=color, outline="", tags="fill"
            )

    # ── helpers ─────────────────────────────────────────────────────────

    def _accent_color(self) -> str:
        if self.mode == "focus":
            return FOCUS_COLOR
        elif self.mode == "short_break":
            return BREAK_COLOR
        else:
            return LONG_BREAK_COLOR

    def _mode_label(self) -> str:
        return {"focus": "专注", "short_break": "☕ 短休息",
                "long_break": "🌴 长休息"}[self.mode]

    def _format_time(self, seconds: int) -> str:
        m, s = divmod(seconds, 60)
        return f"{m:02d}:{s:02d}"

    def _update_display(self):
        self.lbl_timer.config(text=self._format_time(self.remaining))
        self.lbl_mode.config(text=self._mode_label(), fg=self._accent_color())
        ratio = self.remaining / self.total_seconds if self.total_seconds else 1.0
        self._draw_progress(ratio)
        # update counter
        self.lbl_counter.config(text=f"🍅 × {self.completed}")

    def _center_window(self):
        self.root.update_idletasks()
        w, h = 360, 340
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _toggle_top(self):
        self.root.attributes("-topmost", self.always_on_top.get())

    def _on_close(self):
        self.running = False
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
        self.root.destroy()

    # ── timer logic ─────────────────────────────────────────────────────

    def _start(self):
        if self.running and not self.paused:
            return  # already running
        if self.paused:
            # resume
            self.paused = False
        else:
            # fresh start – set duration if not already started
            if self.remaining <= 0:
                self._set_duration()
        self.running = True
        self.btn_start.config(state="disabled")
        self.btn_pause.config(state="normal")
        self._tick()

    def _pause(self):
        if not self.running:
            return
        self.paused = True
        self.running = False
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None
        self.btn_start.config(state="normal", text="▶  继续")
        self.btn_pause.config(state="disabled")

    def _reset(self):
        self.running = False
        self.paused = False
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None
        self._set_duration()
        self._update_display()
        self.btn_start.config(state="normal", text="▶  开始")
        self.btn_pause.config(state="disabled")

    def _set_duration(self):
        if self.mode == "focus":
            self.remaining = FOCUS_MINUTES * 60
        elif self.mode == "short_break":
            self.remaining = SHORT_BREAK_MINUTES * 60
        else:
            self.remaining = LONG_BREAK_MINUTES * 60
        self.total_seconds = self.remaining

    def _tick(self):
        if not self.running:
            return
        self.remaining -= 1
        self._update_display()

        if self.remaining <= 0:
            self._on_complete()
            return

        self._after_id = self.root.after(1000, self._tick)

    def _on_complete(self):
        self.running = False
        self._after_id = None

        # notify
        self._play_sound()
        self._flash_window()

        if self.mode == "focus":
            self.completed += 1
            self._update_display()
            messagebox.showinfo(
                "番茄钟完成 🎉",
                "专注时间到！休息一下吧～"
            )
            # decide next mode
            if self.completed % POMODOROS_BEFORE_LONG_BREAK == 0:
                self.mode = "long_break"
            else:
                self.mode = "short_break"
        else:
            msg = "长休息结束！" if self.mode == "long_break" else "短休息结束！"
            messagebox.showinfo("休息结束", f"{msg}\n开始新的番茄钟吧 💪")
            self.mode = "focus"

        self._set_duration()
        self._update_display()
        self.btn_start.config(state="normal", text="▶  开始")
        self.btn_pause.config(state="disabled")

    # ── notifications ───────────────────────────────────────────────────

    def _play_sound(self):
        """Play a completion sound. Uses winsound on Windows, terminal bell as fallback."""

        def _beep():
            if IS_WINDOWS:
                import winsound
                # play a pleasant ascending tone pattern
                winsound.Beep(523, 150)   # C5
                time.sleep(0.05)
                winsound.Beep(659, 150)   # E5
                time.sleep(0.05)
                winsound.Beep(784, 300)   # G5
            else:
                # terminal bell x3
                for _ in range(3):
                    print("\a", end="", flush=True)
                    time.sleep(0.3)

        threading.Thread(target=_beep, daemon=True).start()

    def _flash_window(self):
        """Briefly flash the window to draw attention."""
        try:
            # change bg briefly
            flash_colors = ["#DC9114", BG_COLOR, "#DC9114", BG_COLOR, "#DC9114", BG_COLOR]
            for i, c in enumerate(flash_colors):
                self.root.after(i * 200, lambda clr=c: self.root.configure(bg=clr))
        except Exception:
            pass


# ── entry point ────────────────────────────────────────────────────────────

def main():
    root = tk.Tk()
    app = PomodoroApp(root)
    # apply always-on-top from default
    app._toggle_top()
    root.mainloop()


if __name__ == "__main__":
    main()
