import hashlib, json, tempfile, unittest, urllib.error, urllib.request
from pathlib import Path
from unittest.mock import patch, MagicMock
from engine import Engine, ProviderError, request_json, remote_url_allowed, NoRedirect, GATEWAYS
from database_backup import create_backup
from release_manifest import ASSETS, MODULES, make_manifest, verify_assets
import sqlite3

class SecurityTests(unittest.TestCase):
    def test_official_origins_and_rejected_destinations(self):
        for url in [v[0]+'/models' for v in GATEWAYS.values()]+['https://api.openai.com/v1/models','https://api.anthropic.com/v1/models','https://generativelanguage.googleapis.com/v1beta/models?pageSize=100']:
            self.assertTrue(remote_url_allowed(url),url)
        for url in ['http://api.openai.com/v1/models','https://api.openai.com.evil.invalid','https://api.openai.com@evil.invalid','https://api.openai.com:444','https://127.0.0.1','https://api.openai.com/#x','https://user@api.openai.com','https://api.openai.com/\\bad']:
            self.assertFalse(remote_url_allowed(url),url)
            with patch('engine.urllib.request.build_opener') as net:
                with self.assertRaises(ProviderError): request_json(url,headers={'Authorization':'Bearer fixture'})
                net.assert_not_called()
    def test_redirect_never_followed(self):
        req=urllib.request.Request('https://api.openai.com/v1/models',headers={'Authorization':'Bearer fixture'})
        self.assertIsNone(NoRedirect().redirect_request(req,None,302,'found',{},'https://evil.invalid'))
        for code in (301,302,303,307,308):
            with self.subTest(code=code), patch('engine.urllib.request.build_opener') as builder:
                builder.return_value.open.side_effect=urllib.error.HTTPError(req.full_url,code,'redirect',{'Location':'https://evil.invalid'},None)
                with self.assertRaisesRegex(ProviderError,'Redirecionamento remoto bloqueado'): request_json(req.full_url,headers={'Authorization':'Bearer fixture'})
                self.assertIsInstance(builder.call_args.args[0],NoRedirect)
                self.assertEqual(builder.return_value.open.call_count,1)
    def test_successful_https_call(self):
        with patch('engine.urllib.request.build_opener') as b:
            b.return_value.open.return_value.__enter__.return_value.read.return_value=b'{"ok":true}'
            self.assertEqual(request_json('https://api.openai.com/v1/models'),{'ok':True})

class BackupTests(unittest.TestCase):
    def test_backup_is_consistent_and_original_preserved(self):
        from contextlib import closing
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);e=Engine(root/'live.db')
            try:
                pid=e.create('Teste','Objetivo',1)
                r=create_backup(e,root/'backups')
                path=Path(r['path'])
                self.assertEqual(r['sha256'],hashlib.sha256(path.read_bytes()).hexdigest())
                self.assertEqual(r['projects'],1)
                with closing(sqlite3.connect(path)) as c:
                    self.assertEqual(c.execute('SELECT name FROM projects WHERE id=?',(pid,)).fetchone()[0],'Teste')
                    self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                e.create('Outro','Objetivo',1)
                with closing(sqlite3.connect(path)) as c: self.assertEqual(c.execute('SELECT count(*) FROM projects').fetchone()[0],1)
                self.assertNotEqual(r['path'],create_backup(e,root/'backups')['path'])
                self.assertEqual(len(e.projects()),2)
            finally: e.close_recovery();e.pool.shutdown()
    def test_backup_preserves_protected_blob(self):
        from contextlib import closing
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);e=Engine(root/'live.db')
            try:
                with e.db() as c: c.execute('INSERT INTO motor_credentials VALUES(1,?)',(b'opaque-protected-fixture',))
                r=create_backup(e,root/'backups')
                with closing(sqlite3.connect(r['path'])) as c:
                    self.assertEqual(c.execute('SELECT protected FROM motor_credentials').fetchone()[0],b'opaque-protected-fixture')
            finally: e.close_recovery();e.pool.shutdown()

class ManifestTests(unittest.TestCase):
    def test_packaged_resource_inventory_and_version(self):
        root=Path(__file__).resolve().parent.parent
        m=make_manifest(root,'a'*40)
        self.assertEqual(m['version'],(root/'VERSION').read_text().strip())
        self.assertEqual(set(m['source_modules']),set(MODULES))
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)
            for name in ASSETS:
                p=dest/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((root/name).read_bytes())
            (dest/'release.json').write_text(json.dumps(m),encoding='utf-8')
            self.assertEqual(verify_assets(dest)['assets_verified'],len(ASSETS))
            (dest/'ui/app.js').write_text('alterado',encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'Arquivo empacotado divergente'): verify_assets(dest)

if __name__=='__main__': unittest.main()
