"""Loopback SSH endpoints stay usable with an unrelated internet proxy set."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
import threading
import unittest
from unittest.mock import patch

from b11_api_client import exchange


class ClientProxyTests(unittest.TestCase):
    def test_ssh_loopback_bypasses_internet_proxy(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"status":"ok"}')

            def log_message(self, *_):
                pass

        server = HTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with patch.dict(os.environ, {'http_proxy': 'http://127.0.0.1:1',
                                         'HTTP_PROXY': 'http://127.0.0.1:1',
                                         'no_proxy': '', 'NO_PROXY': ''}):
                code, _, body = exchange(f'http://127.0.0.1:{server.server_port}/health')
            self.assertEqual(code, 200)
            self.assertEqual(body, b'{"status":"ok"}')
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
