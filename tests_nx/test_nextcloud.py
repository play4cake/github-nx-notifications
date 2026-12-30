# EN: Simple tests of nextcloud/notify.py, run while the image is built (no network: parsing and messages only).
# RU: Простые тесты nextcloud/notify.py, идут при сборке образа (без сети: только разбор и сообщения).
import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = next(p for p in (os.path.join(HERE, "..", "nextcloud", "notify.py"),
                       os.path.join(HERE, "..", "src", "nextcloud", "notify.py")) if os.path.exists(p))


def load(lang="en"):
    os.environ.update({"NC_USER": "u", "NC_APP_PASSWORD": "p", "TG_BOT_TOKEN": "", "TG_CHAT_ID": "",
                       "STATE_DIR": "/tmp/nx-test-state", "DRY_RUN": "1", "UI_LANG": lang})
    spec = importlib.util.spec_from_file_location("nc_notify", SRC)
    m = importlib.util.module_from_spec(spec)
    # EN: main() does not run: it is under if __name__ == "__main__"
    # RU: main() не запускается: он под if __name__ == "__main__"
    spec.loader.exec_module(m)
    return m


ACTS = [{"type": "file_deleted", "objects": {"1": "/docs/a<b>.txt"}},
        {"type": "virus_detected", "object_name": "x.exe",
         "subject_rich": ["", {"virus": {"name": "Eicar-Test"}}]}]


class NextcloudNotify(unittest.TestCase):
    def test_human_sizes(self):
        m = load("en")
        self.assertEqual(m.human(512), "512 B")
        self.assertEqual(m.human(1536), "1.5 KB")
        m = load("ru")
        self.assertEqual(m.human(512), "512 Б")
        self.assertEqual(m.human(1536), "1,5 КБ")

    def test_message_deleted_and_virus(self):
        # EN: file_deleted and virus_detected do not query Nextcloud (file_size is only for created/changed)
        # RU: file_deleted и virus_detected не обращаются к Nextcloud (file_size только для created/changed)
        text, sound = load("en").build_message(ACTS)
        self.assertIn("Deleted (1)", text)
        self.assertIn("a&lt;b&gt;.txt", text)          # the file name is HTML-escaped · имя файла экранировано для HTML
        self.assertIn("<code>Eicar-Test</code> — file x.exe", text)
        self.assertTrue(sound)                          # a virus comes with sound · вирус приходит со звуком
        text, _ = load("ru").build_message(ACTS)
        self.assertIn("Удалено (1)", text)
        self.assertIn("Найден вирус (1)", text)

    def test_unknown_language_falls_back_to_english(self):
        text, _ = load("de").build_message(ACTS)
        self.assertIn("Virus found (1)", text)

    def test_message_empty(self):
        self.assertEqual(load().build_message([{"type": "comment"}]), (None, False))


if __name__ == "__main__":
    unittest.main()
