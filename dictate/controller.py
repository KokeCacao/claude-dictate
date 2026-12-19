"""Coordinate the physical hold, Claude tap mode, and asynchronous clipboard delivery."""
import time

from .voice import composer, login_required, screen_issue


class Controller:
    def __init__(self, session, changed, preview, deliver, clock=time.monotonic):
        self.session = session
        self.changed = changed
        self.preview = preview
        self.deliver = deliver
        self.clock = clock
        self.state = "off"
        self.message = ""
        self.held = False
        self.final = None
        self.last_text = ""
        self.last_change = 0
        self.submitted = False
        self.started = 0
        self.generation = 0
        self.ready_notice = ""

    def status(self, state, message):
        if (self.state, self.message) != (state, message):
            self.state, self.message = state, message
            self.changed(state, message)

    def connect(self, message="正在连接 Claude", notice=""):
        self.generation += 1
        self.held = False
        self.final = None
        self.preview("")
        self.ready_notice = notice
        self.started = self.clock()
        self.status("starting", message)
        try:
            self.session.start()
        except (RuntimeError, OSError) as err:
            self.status("error", str(err))

    def pause(self):
        self.generation += 1
        self.held = False
        self.final = None
        self.session.close()
        self.preview("")
        self.status("paused", "已暂停")

    def require_login(self):
        # Never replay a draft or resume recording under a different account.
        if self.state in {"arming", "recording", "finishing"}:
            self._escape()
        self.held = False
        self.final = None
        self.last_text = ""
        self.preview("")
        self.status("login", "Claude 登录已失效，重新登录后听写将自动恢复")

    def press(self):
        if self.state != "ready":
            return
        try:
            screen = self.session.screen()
            prompt = composer(screen)
            if login_required(screen, prompt):
                self.require_login()
                return
            if prompt is None or prompt.text or prompt.recording:
                self.connect("正在清理听写会话，请稍后再试")
                return
            self.session.key("Space")
        except RuntimeError as err:
            self.status("error", str(err))
            return
        self.held = True
        self.final = None
        self.submitted = False
        self.last_text = ""
        self.last_change = self.started = self.clock()
        self.status("arming", "正在打开麦克风")

    def release(self):
        self.held = False
        if self.state == "captured":
            self._deliver_final()
        elif self.state == "recording":
            # Read a fresh footer: Space after an automatic stop could start another recording.
            self.tick()

    def _escape(self):
        try:
            self.session.key("Escape")
        except RuntimeError:
            pass

    def cancel(self):
        if self.state in {"arming", "recording", "finishing", "captured"}:
            self._escape()
            # A late hook can only reach the old socket.
            self.connect("听写已取消")

    def _deliver_final(self):
        text, self.final = self.final, None
        self.preview("")
        if not text or not text.strip():
            self.status("ready", "没有识别到语音")
            return
        generation = self.generation
        self.status("pasting", "正在填入文字")

        def delivered(ok, reason):
            if generation == self.generation:
                self.status("ready", "就绪" if ok else reason)
        self.deliver(text, delivered)

    def _receive(self, text):
        self.final = text
        if self.held:
            self.preview(text)
            self.status("captured", "已识别，松开右 Ctrl 填入")
        else:
            self._deliver_final()

    def _finish(self, now):
        self.started = self.last_change = now
        self.submitted = False
        self.status("finishing", "正在转写")

    def _poll_active(self, screen, prompt, now):
        if prompt and prompt.text != self.last_text:
            self.last_text = prompt.text
            self.last_change = now
            if prompt.text:
                self.preview(prompt.text)
        if self.state == "arming":
            if prompt and prompt.recording:
                self.status("recording", "录音中")
            elif now - self.started > 5:
                self.connect(notice=screen_issue(screen) or "麦克风未开始录音，请检查 Claude 终端")
                return
        if self.state == "recording":
            if not self.held and prompt and prompt.recording:
                self.session.key("Space")
                self._finish(now)
            elif prompt and not prompt.recording:
                self._finish(now)
        elif self.state == "finishing":
            footer = prompt.footer.lower() if prompt else ""
            if (prompt and not prompt.recording and prompt.text and not self.submitted
                    and now - self.last_change >= 0.55
                    and not any(word in footer for word in ("processing", "transcribing", "finalizing"))):
                # Short utterances, and newer CLI automatic stops, leave a draft in the composer.
                self.session.key("Enter")
                self.submitted = True
            elif "no speech" in footer and not self.last_text:
                self._receive("")
            elif now - self.started > 12:
                self.connect(notice="本段没有返回文字，请再试一次")

    def tick(self):
        now = self.clock()
        if self.state in {"off", "paused", "error", "pasting", "captured", "login"}:
            return True
        active = self.state in {"arming", "recording", "finishing"}
        try:
            text = self.session.receive()
            if text is not None and active:
                self._receive(text)
                return True
            screen = self.session.screen()
            prompt = composer(screen)
            if login_required(screen, prompt):
                self.require_login()
            elif active:
                self._poll_active(screen, prompt, now)
            elif self.state in {"starting", "setup"}:
                problem = screen_issue(screen)
                if prompt and not problem:
                    self.status("ready", self.ready_notice or "就绪")
                elif problem or now - self.started > 10:
                    self.status("setup", problem or "请从顶栏打开 Claude 终端，检查启动提示")
            elif self.state == "ready" and not prompt:
                self.status("setup", screen_issue(screen) or "请查看 Claude 终端")
        except (OSError, RuntimeError) as err:
            self.held = False
            self.status("error", str(err))
        return True
