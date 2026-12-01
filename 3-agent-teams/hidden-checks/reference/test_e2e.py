import json
import socket
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class TestE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = free_port()
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.srv = subprocess.Popen([sys.executable, "server.py", "--port", str(cls.port)])
        for _ in range(50):
            try:
                urllib.request.urlopen(cls.base + "/", timeout=1)
                break
            except OSError:
                time.sleep(0.2)

    @classmethod
    def tearDownClass(cls):
        cls.srv.terminate()
        cls.srv.wait(5)

    def listing(self):
        with urllib.request.urlopen(self.base + "/api/options") as r:
            return {p["id"]: p["votes"] for p in json.load(r)["options"]}

    def vote(self, option_id):
        return urllib.request.urlopen(urllib.request.Request(self.base + "/api/options/" + option_id, method="POST"))

    def test_home_page(self):
        with urllib.request.urlopen(self.base + "/") as r:
            self.assertEqual(r.status, 200)

    def test_at_least_two_options(self):
        self.assertGreaterEqual(len(self.listing()), 2)

    def test_vote_adds_one(self):
        before = self.listing()
        self.vote("go").close()
        self.assertEqual(self.listing()["go"], before["go"] + 1)

    def test_unknown_option(self):
        with self.assertRaises(urllib.error.HTTPError) as c:
            self.vote("no-such-option")
        self.assertEqual(c.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
