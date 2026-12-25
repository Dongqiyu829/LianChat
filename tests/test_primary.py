"""No real network or credentials. Test public site selection before packaging."""
import io
import json
import unittest
from email.message import Message
from unittest.mock import patch
from windows.primary import main_origin, verify_server, NoRedirect

BASE='https://chat.example.org'
INFO={'server':'a'*32,'origin':BASE,'demo':False}

class Response(io.BytesIO):
    status=200
    def __init__(self,data,mime='application/json'):
        super().__init__(json.dumps(data).encode())
        self.headers=Message()
        self.headers.add_header('Content-Type',mime)

class TestPrimary(unittest.TestCase):
    def test_normalization(self):
        self.assertEqual(main_origin('HTTPS://CHAT.EXAMPLE.ORG:443/'),BASE)
        self.assertEqual(main_origin(BASE+':8443/'),BASE+':8443')
        self.assertEqual(main_origin('https://10.1.2.3'), 'https://10.1.2.3')

    def test_rejected_build_arguments(self):
        for value in ['', 'http://chat.example.org', 'http://127.0.0.1:8818', 'https://127.0.0.1',
                      'https://127.1', 'https://0177.0.0.1', 'https://a..org','https://localhost',
                      'https://demo.lianchat.invalid','https://example.localhost','https://a.invalid.',
                      'https://bad/name', 'https://chat.example.org:0',BASE+':65536',BASE+':0443',
                      BASE+'?invite=do-not-include',BASE+'#secret',BASE+'/v1/info',
                      'https://name:secret@chat.example.org','https://a.com\\@b.com',
                      BASE+'"/><script>',BASE+'\n',BASE+';echo','https://169.254.169.254']:
            with self.subTest(value=value), self.assertRaises(ValueError):
                main_origin(value)

    @patch('windows.primary.urllib.request.build_opener')
    def test_validation_gets_public_info_only(self,opener):
        opener.return_value.open.return_value=Response(INFO)
        verify_server(BASE)
        req=opener.return_value.open.call_args.args[0]
        self.assertEqual((req.get_method(),req.full_url),('GET',BASE+'/v1/info'))
        self.assertIsNone(req.data)
        self.assertEqual(req.header_items(),[('Accept','application/json')])
        self.assertIs(opener.call_args.args[0],NoRedirect)
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,'',{},BASE))

    @patch('windows.primary.urllib.request.build_opener')
    def test_invalid_server_responses(self,opener):
        for item in [dict(INFO,demo=True),dict(INFO,demo=0),dict(INFO,origin='https://other.example.org'),
                     dict(INFO,server=''),dict(INFO,server=12),[],None,dict(INFO,other='x'*4500)]:
            opener.return_value.open.return_value=Response(item)
            with self.assertRaises(ValueError):verify_server(BASE)
        opener.return_value.open.return_value=Response(INFO,'text/html')
        with self.assertRaises(ValueError):verify_server(BASE)
        opener.return_value.open.side_effect=TimeoutError()
        with self.assertRaises(ValueError):verify_server(BASE)
