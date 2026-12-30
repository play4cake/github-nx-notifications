# EN: nextcloud/notify.py stops on SIGTERM at once: in the pause between polls and during a request to Nextcloud
#   (without a handler PID 1 of a container ignores SIGTERM, and the container gets SIGKILL after its stop timeout).
# RU: nextcloud/notify.py сразу останавливается по SIGTERM: в паузе между опросами и во время запроса к Nextcloud
#   (без обработчика PID 1 контейнера игнорирует SIGTERM, и контейнер получает SIGKILL после таймаута остановки).
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .test_nextcloud import SRC


class NC(BaseHTTPRequestHandler):
    """EN: A fake Nextcloud: hang=True takes the request and says nothing for 30 s; otherwise an empty activity list.
    RU: Поддельный Nextcloud: hang=True принимает запрос и молчит 30 с; иначе пустой список активности.
    """
    def log_message(self, *a): pass

    def do_GET(self):
        self.server.hits.append(self.path)
        if self.server.hang:
            time.sleep(30)
            return
        raw = json.dumps({"ocs": {"data": []}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Stop(unittest.TestCase):
    def setUp(self):
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), NC)
        self.srv.hits, self.srv.hang, self.srv.daemon_threads = [], False, True
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.tmp.cleanup()

    def start(self):
        env = {"PATH": os.environ.get("PATH", ""), "NC_URL": f"http://127.0.0.1:{self.srv.server_address[1]}",
               "NC_USER": "u", "NC_APP_PASSWORD": "p", "DRY_RUN": "1", "START_FROM": "5", "POLL_SEC": "30",
               "STATE_DIR": self.tmp.name, "HEALTH_PORT": str(free_port()), "UI_LANG": "en"}
        return subprocess.Popen([sys.executable, "-I", SRC], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def stop(self, p):
        try:
            t0 = time.time()
            while not self.srv.hits and time.time() - t0 < 10:
                time.sleep(0.05)
            self.assertTrue(self.srv.hits, "notify.py never asked Nextcloud")
            time.sleep(0.3)
            t1 = time.time()
            p.send_signal(signal.SIGTERM)
            out, _ = p.communicate(timeout=8)
            return p.returncode, out, time.time() - t1
        finally:
            if p.poll() is None:
                p.kill()
                p.communicate()

    def test_stop_while_waiting_between_polls(self):
        # EN: the poll is done, then the pause of POLL_SEC=30
        # RU: опрос выполнен, дальше пауза POLL_SEC=30
        rc, out, took = self.stop(self.start())
        self.assertEqual(rc, 0, out)
        self.assertLess(took, 3, out)
        self.assertIn("stopped", out)
        self.assertNotIn("Traceback", out)

    def test_stop_during_request(self):
        self.srv.hang = True  # the request to Nextcloud hangs (timeout 30 s) · запрос к Nextcloud зависает (таймаут 30 с)
        rc, out, took = self.stop(self.start())
        self.assertEqual(rc, 0, out)
        self.assertLess(took, 3, out)
        self.assertIn("stopped (SIGTERM during a network request)", out)
        self.assertNotIn("Traceback", out)


if __name__ == "__main__":
    unittest.main()
