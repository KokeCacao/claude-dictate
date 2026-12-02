import json
import stat
import tempfile
import unittest
from pathlib import Path


class HistoryTests(unittest.TestCase):
    def test_recovers_only_dictation_hooks_and_keeps_new_results_across_restarts(self):
        from dictate.history import History

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = Path("/private/voice")
            project = root / "profile/projects/-private-voice"
            project.mkdir(parents=True)
            log = project / "session.jsonl"
            def utterance(uid, text, reason="Dictation captured", cwd=str(workspace)):
                return [
                    dict(type="user", cwd=cwd, uuid=uid, timestamp="2025-03-02T12:40:21.123Z",
                         message=dict(role="user", content=text)),
                    dict(type="user", cwd=cwd, isMeta=True, message=dict(role="user", content="hook note")),
                    dict(type="system", cwd=cwd, promptSubmitEnding=dict(
                        ending=dict(kind="stopped_by_hook", reason=reason))),
                ]
            records = (utterance("a", "第一句\n原文") + utterance("b", "ordinary Claude turn", "other hook")
                       + utterance("c", "other workspace", cwd="/private/elsewhere")
                       + utterance("d", "未粘贴", "Dictation receiver unavailable"))
            log.write_text("".join(json.dumps(row) + "\n" for row in records) + '{"incomplete"')
            (project / "missing.jsonl").symlink_to(project / "vanished")
            path = root / "data/history.sqlite3"
            history = History(path, workspace, [root / "profile"])
            self.assertEqual([text for _, text in history.entries()], ["未粘贴", "第一句\n原文"])
            history.add("又一句\n分行")
            history.add("又一句\n分行")
            history.close()
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            reopened = History(path, workspace, [root / "profile"])
            self.assertEqual([text for _, text in reopened.entries()],
                             ["又一句\n分行", "又一句\n分行", "未粘贴", "第一句\n原文"])
            reopened.close()
