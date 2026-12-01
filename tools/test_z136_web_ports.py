"""Z136: porty zajęte, port systemowy i rzeczywiste żądanie HTTP."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import caselab_web_server as web
from _pytest_server_helpers import start_server_thread, stop_server_thread

class WebPortTests(unittest.TestCase):
    def test_exhausted_range_uses_system_port_and_serves_http(self):
        original = web.CaseLabHTTPServer
        attempted = []
        def factory(address, handler):
            attempted.append(address[1])
            if address[1]: raise OSError('port zajęty')
            return original(address, handler)
        with patch.object(web, 'CaseLabHTTPServer', side_effect=factory):
            server = web.create_local_server(8820)
        self.assertEqual(attempted, list(range(8820,8830)) + [0])
        self.assertEqual(server.server_address[0], '127.0.0.1')
        self.assertGreater(server.server_address[1], 0)
        thread = start_server_thread(server)
        try:
            with urlopen(f'http://127.0.0.1:{server.server_address[1]}/api/default-project', timeout=3) as response:
                self.assertEqual(response.status, 200)
                self.assertTrue(json.load(response))
        finally:
            stop_server_thread(server, thread)
    def test_real_occupied_port_is_not_reused(self):
        first = web.create_local_server(0)
        try:
            second = web.create_local_server(first.server_address[1])
            try: self.assertNotEqual(first.server_address[1], second.server_address[1])
            finally: second.server_close()
        finally: first.server_close()
    def test_all_bind_failures_report_original_error(self):
        with patch.object(web, 'CaseLabHTTPServer', side_effect=OSError('access denied')):
            with self.assertRaisesRegex(RuntimeError, 'access denied'):
                web.create_local_server(0)
    def test_port_bounds(self):
        for port in (-1,65536):
            with self.assertRaises(ValueError): web.create_local_server(port)
        with patch.object(web, 'CaseLabHTTPServer', side_effect=OSError('blocked')) as factory:
            with self.assertRaises(RuntimeError): web.create_local_server(65535)
            self.assertEqual([c.args[0][1] for c in factory.call_args_list], [65535,0])

if __name__ == '__main__': unittest.main(verbosity=2)
