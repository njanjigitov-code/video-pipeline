r"""J.A.R.V.I.S. HUD — окно с «реактором», которое показывает, что Джарвис сейчас делает:
Слушаю / Думаю / Анализирую экран / Говорю, и журнал разговора и действий.

Запуск: hud.bat (или .venv\Scripts\python.exe hud.py).
Можно говорить голосом или писать в строку внизу окна (Enter — отправить)."""
import math
import queue
import threading
import time
import tkinter as tk

from main import (SYSTEM_PROMPT, CHAT_STYLE, TOOLS, TOOL_FUNCTIONS, EXIT_WORDS,
                  CLEAR_WORDS, think_safe, console)
from core.brain import Brain
from llm.providers.claude import ClaudeProvider
from tools.voice import speak
from tools.ears import listen
from tools import status

# Что показывать, когда Джарвис вызывает инструмент
TOOL_STATUS = {
    "analyze_screen": "Анализирую экран",
    "get_screen_size": "Анализирую экран",
    "get_system_info": "Проверяю систему",
    "open_website": "Открываю сайт",
    "run_command": "Выполняю команду",
    "read_file": "Читаю файл",
    "write_file": "Записываю файл",
    "click_mouse": "Кликаю мышью",
    "scroll_mouse": "Прокручиваю",
    "type_text": "Печатаю текст",
    "press_keys": "Нажимаю клавиши",
    "minimize_window": "Управляю окнами",
    "maximize_window": "Управляю окнами",
    "close_window": "Управляю окнами",
    "make_voiceover": "Делаю озвучку",
}

COLORS = {
    "idle": "#00d8ff",
    "listen": "#00ffa6",
    "think": "#ffb000",
    "work": "#ff5ad1",
    "speak": "#7fe8ff",
}
SPEED = {"idle": 0.6, "listen": 1.2, "think": 3.5, "work": 2.5, "speak": 1.8}

BG = "#05080d"

COMMAND_FILE = r"E:\JARVIS\komanda.txt"   # сюда пишете команду и сохраняете (Ctrl+S)
ANSWER_FILE = r"E:\JARVIS\otvet.txt"      # сюда дописываются ответы


def wrap_tools(funcs):
    """Оборачивает инструменты: перед вызовом — статус на экране и строка в журнале."""
    wrapped = {}
    for name, fn in funcs.items():
        def make(name=name, fn=fn):
            def call(*args, **kwargs):
                text = TOOL_STATUS.get(name, "Работаю")
                detail = ""
                if kwargs:
                    first = str(next(iter(kwargs.values())))
                    detail = f": {first[:50]}" if first else ""
                status.set_status(text + "…", "work")
                status.log(f"▸ {text}{detail}")
                try:
                    return fn(*args, **kwargs)
                finally:
                    status.set_status("Думаю…", "think")
            return call
        wrapped[name] = make()
    return wrapped


class HUD:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("J.A.R.V.I.S.")
        self.root.configure(bg=BG)
        self.root.geometry("560x820")
        self.root.minsize(460, 640)

        self.events = queue.Queue()      # из рабочих потоков в окно
        self.inbox = queue.Queue()       # реплики пользователя для Джарвиса
        self.idle = threading.Event()    # Джарвис свободен — можно слушать микрофон
        self.mic_on = True
        self.running = True

        self.kind = "idle"
        self.angle = 0.0
        self.pulse = 0.0

        tk.Label(self.root, text="J.A.R.V.I.S.", fg=COLORS["idle"], bg=BG,
                 font=("Consolas", 22, "bold")).pack(pady=(14, 0))
        tk.Label(self.root, text="JUST A RATHER VERY INTELLIGENT SYSTEM", fg="#2c6f80", bg=BG,
                 font=("Consolas", 8)).pack()

        self.canvas = tk.Canvas(self.root, width=320, height=320, bg=BG, highlightthickness=0)
        self.canvas.pack(pady=6)

        self.status_var = tk.StringVar(value="Запуск…")
        self.status_lbl = tk.Label(self.root, textvariable=self.status_var, fg=COLORS["idle"],
                                   bg=BG, font=("Consolas", 16, "bold"))
        self.status_lbl.pack(pady=(0, 8))

        frame = tk.Frame(self.root, bg="#0a3a48", bd=1)
        frame.pack(fill="both", expand=True, padx=14)
        self.log = tk.Text(frame, bg="#070d14", fg="#bfefff", insertbackground="#bfefff",
                           font=("Consolas", 10), wrap="word", relief="flat", padx=8, pady=6,
                           state="disabled")
        self.log.pack(fill="both", expand=True)
        self.log.tag_config("you", foreground="#00ffa6")
        self.log.tag_config("jarvis", foreground="#7fe8ff")
        self.log.tag_config("act", foreground="#ff8ae0")
        self.log.tag_config("err", foreground="#ff6b6b")
        self.log.tag_config("time", foreground="#2c6f80")

        bottom = tk.Frame(self.root, bg=BG)
        bottom.pack(fill="x", padx=14, pady=10)
        self.entry = tk.Entry(bottom, bg="#0b1620", fg="#e8fbff", insertbackground="#e8fbff",
                              font=("Consolas", 11), relief="flat")
        self.entry.pack(side="left", fill="x", expand=True, ipady=6)
        self.entry.bind("<Return>", self.on_enter)
        self.mic_btn = tk.Button(bottom, text="🎤 вкл", command=self.toggle_mic, bg="#0a3a48",
                                 fg="#e8fbff", relief="flat", font=("Consolas", 10), width=8)
        self.mic_btn.pack(side="left", padx=(8, 0), ipady=3)

        status.subscribe(lambda text, kind: self.events.put((kind, text)))
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(30, self.animate)
        self.root.after(50, self.pump)

    # ---------- окно ----------
    def write(self, text, tag=""):
        self.log.configure(state="normal")
        self.log.insert("end", time.strftime("%H:%M  "), "time")
        self.log.insert("end", text + "\n", tag)
        self.log.see("end")
        self.log.configure(state="disabled")

    def pump(self):
        try:
            while True:
                kind, text = self.events.get_nowait()
                if kind == "log":
                    self.write(text, "act")
                elif kind == "you":
                    self.write("Вы: " + text, "you")
                elif kind == "jarvis":
                    self.write("JARVIS: " + text, "jarvis")
                elif kind == "err":
                    self.write(text, "err")
                elif kind == "close":
                    self.root.destroy()
                    return
                else:
                    self.kind = kind if kind in COLORS else "work"
                    self.status_var.set(text)
                    self.status_lbl.configure(fg=COLORS[self.kind])
        except queue.Empty:
            pass
        self.root.after(50, self.pump)

    def animate(self):
        c = self.canvas
        c.delete("all")
        col = COLORS.get(self.kind, COLORS["idle"])
        cx = cy = 160
        self.angle = (self.angle + SPEED.get(self.kind, 1)) % 360
        self.pulse += 0.12 if self.kind in ("listen", "speak") else 0.05
        p = (math.sin(self.pulse) + 1) / 2

        # шкала по кругу
        for i in range(60):
            a = math.radians(i * 6 + self.angle * 0.3)
            r1, r2 = 148, 140 if i % 5 else 132
            c.create_line(cx + r1 * math.cos(a), cy + r1 * math.sin(a),
                          cx + r2 * math.cos(a), cy + r2 * math.sin(a), fill="#13414d", width=2)
        # вращающиеся дуги
        for r, w, ext, k in ((122, 6, 70, 1), (122, 6, 70, 1.0001), (104, 3, 110, -1.6), (88, 8, 40, 2.2)):
            for off in (0, 180):
                c.create_arc(cx - r, cy - r, cx + r, cy + r, start=self.angle * k + off,
                             extent=ext, style="arc", outline=col, width=w)
        c.create_oval(cx - 128, cy - 128, cx + 128, cy + 128, outline="#0e3340", width=1)
        c.create_oval(cx - 72, cy - 72, cx + 72, cy + 72, outline=col, width=2)
        # ядро — пульсирует
        core = 34 + 10 * p
        for i, shade in enumerate(("#0a2a33", "#0f4b5c", col)):
            rr = core + (2 - i) * 9
            c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, outline="", fill=shade)
        c.create_oval(cx - 14, cy - 14, cx + 14, cy + 14, outline="", fill="#eaffff")
        # треугольник реактора
        for i in range(3):
            a = math.radians(self.angle * -0.8 + i * 120)
            c.create_line(cx + 50 * math.cos(a), cy + 50 * math.sin(a),
                          cx + 66 * math.cos(a), cy + 66 * math.sin(a), fill=col, width=5)
        self.root.after(30, self.animate)

    def on_enter(self, _e=None):
        text = self.entry.get().strip()
        if text:
            self.entry.delete(0, "end")
            self.inbox.put(text)

    def toggle_mic(self):
        self.mic_on = not self.mic_on
        self.mic_btn.configure(text="🎤 вкл" if self.mic_on else "🎤 выкл")
        status.set_status("Слушаю" if self.mic_on else "Микрофон выключен — пишите внизу",
                          "listen" if self.mic_on else "idle")

    def close(self):
        self.running = False
        self.root.destroy()

    # ---------- рабочие потоки ----------
    def mail_loop(self):
        """Почтовый ящик: команда из komanda.txt выполняется, когда файл сохранён (Ctrl+S)."""
        import os
        if not os.path.exists(COMMAND_FILE):
            open(COMMAND_FILE, "w", encoding="utf-8").close()
        try:
            last = os.path.getmtime(COMMAND_FILE)
        except OSError:
            last = 0
        while self.running:
            time.sleep(1)
            try:
                mtime = os.path.getmtime(COMMAND_FILE)
            except OSError:
                continue
            if mtime == last:
                continue
            last = mtime
            time.sleep(0.3)               # даём Блокноту дописать файл
            try:
                with open(COMMAND_FILE, encoding="utf-8-sig") as f:
                    command = f.read().strip()
            except UnicodeDecodeError:
                with open(COMMAND_FILE, encoding="cp1251") as f:
                    command = f.read().strip()
            if not command:
                continue
            if command.lower().strip(" .!") in EXIT_WORDS:
                self.inbox.put(command)   # «пока» в файле — выход, как и голосом
                continue
            self.events.put(("log", f"Команда из файла: {command[:80]}"))
            self.inbox.put(("file", command))

    def ear_loop(self):
        """Слушает микрофон, только когда Джарвис свободен (чтобы не слышать самого себя)."""
        while self.running:
            if not self.mic_on or not self.idle.wait(0.3):
                time.sleep(0.2)
                continue
            if not self.inbox.empty():
                time.sleep(0.2)
                continue
            status.set_status("Слушаю", "listen")
            try:
                text = listen()
            except Exception as e:
                self.events.put(("err", f"Микрофон: {e}"))
                time.sleep(2)
                continue
            if text and self.idle.is_set() and self.running:
                self.inbox.put(text)

    def brain_loop(self, brain):
        speak_ = lambda t: (status.set_status("Говорю", "speak"), speak(t))
        self.idle.set()
        speak_("Системы в норме. Слушаю вас.")
        status.set_status("Слушаю" if self.mic_on else "Готов", "listen" if self.mic_on else "idle")
        while self.running:
            try:
                item = self.inbox.get(timeout=0.3)
            except queue.Empty:
                continue
            from_file = isinstance(item, tuple)
            user = item[1] if from_file else item
            self.idle.clear()
            self.events.put(("you", ("файл: " if from_file else "") + user))
            low = user.lower().strip(" .!")
            try:
                if low in EXIT_WORDS:
                    speak_("До связи!")
                    self.running = False
                    self.events.put(("close", ""))
                    return
                if low in CLEAR_WORDS:
                    brain.history.clear()
                    self.events.put(("log", "История очищена"))
                    speak_("Хорошо, начинаем с чистого листа.")
                else:
                    status.set_status("Думаю…", "think")
                    answer = think_safe(brain, user)
                    self.events.put(("jarvis", answer))
                    if from_file:
                        try:
                            with open(ANSWER_FILE, "a", encoding="utf-8") as f:
                                f.write(f"[{time.strftime('%d.%m %H:%M')}] КОМАНДА: {user}\nОТВЕТ: {answer}\n\n")
                        except OSError:
                            pass
                    speak_(answer)
            except Exception as e:
                brain.history.clear()
                self.events.put(("err", f"Ошибка: {e}"))
                speak_("Что-то пошло не так. Попробуйте ещё раз.")
            finally:
                # чтобы ушёл звук из колонок, прежде чем снова слушать
                time.sleep(0.4)
                status.set_status("Слушаю" if self.mic_on else "Готов",
                                  "listen" if self.mic_on else "idle")
                self.idle.set()

    def run(self):
        try:
            llm = ClaudeProvider()
        except RuntimeError as e:
            self.write(f"Ошибка: {e}", "err")
            self.root.mainloop()
            return
        brain = Brain(llm=llm, system_prompt=SYSTEM_PROMPT + CHAT_STYLE, tools=TOOLS,
                      tool_functions=wrap_tools(TOOL_FUNCTIONS))
        self.write("Говорите или пишите внизу. «Пока» — выход, «забудь всё» — очистить.", "time")
        threading.Thread(target=self.brain_loop, args=(brain,), daemon=True).start()
        threading.Thread(target=self.ear_loop, daemon=True).start()
        threading.Thread(target=self.mail_loop, daemon=True).start()
        self.root.mainloop()
        self.running = False


if __name__ == "__main__":
    HUD().run()
