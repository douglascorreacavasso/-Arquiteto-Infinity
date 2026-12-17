# -*- coding: utf-8 -*-
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import resource_guard as rg
from engine import Engine, Providers, ProviderError

GB = 1024 ** 3


def pc(ram_total=32, ram_avail=20, vram_total=12, vram_used=1):
    """PC do Doug: RTX 3060 12 GB. RAM em GB."""
    return rg.readings(reader={'ram': (ram_total * GB, ram_avail * GB), 'vram': (vram_total * GB, vram_used * GB)})


class GuardRules(unittest.TestCase):
    def test_70b_never_fits_and_says_why(self):
        # Caso real 16/12/2026: llama3.1:70b (~40 GB) travou o PC no pré-teste.
        g = rg.check('llama3.1:70b', 40 * GB, pc())
        self.assertFalse(g['ok'])
        self.assertEqual(g['kind'], 'nao_cabe')
        self.assertIn('Não cabe', g['reason'])

    def test_small_model_fits(self):
        g = rg.check('gemma3:4b', int(3.3 * GB), pc())
        self.assertTrue(g['ok'])
        self.assertEqual(g['kind'], 'cabe')

    def test_other_programs_using_ram_blocks_now_but_not_forever(self):
        # Outro programa pesado aberto: RAM em 90% -> modelo médio espera / troca.
        r = pc(ram_total=32, ram_avail=3, vram_used=11)
        self.assertTrue(r['pressure'])
        g = rg.check('qwen2.5-coder:32b', 19 * GB, r)
        self.assertFalse(g['ok'])
        self.assertEqual(g['kind'], 'pressao')
        self.assertEqual(rg.check('qwen2.5-coder:32b', 19 * GB, pc())['kind'], 'cabe')

    def test_already_loaded_model_needs_no_new_memory(self):
        r = pc(ram_avail=4, vram_used=11)
        self.assertTrue(rg.check('gemma3:4b', int(3.3 * GB), r, loaded=True)['ok'])

    def test_tight_memory_unloads_after_use(self):
        g = rg.check('llama3.1:8b', int(4.9 * GB), pc(ram_avail=14, vram_used=10))
        self.assertTrue(g['ok'])
        self.assertEqual(g['keep_alive'], 0)

    def test_unknown_size_under_pressure_waits(self):
        self.assertFalse(rg.check('x', 0, pc(ram_avail=2))['ok'])
        self.assertTrue(rg.check('x', 0, pc())['ok'])


class GuardInEngine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Providers()
        self.p.configure({'local_models': ['gemma3:4b', 'llama3.1:70b']})
        self.e = Engine(Path(self.tmp.name) / 'db.sqlite3', providers=self.p)
        self.pid = self.e.create('P', 'Objetivo', 2)
        self.sizes = {'gemma3:4b': int(3.3 * GB), 'llama3.1:70b': 40 * GB}
        self.patches = [patch('resource_guard.readings', return_value=pc()),
                        patch('resource_guard.model_sizes', return_value=self.sizes),
                        patch('resource_guard.loaded_models', return_value=set())]
        for x in self.patches:
            x.start()

    def tearDown(self):
        for x in self.patches:
            x.stop()
        self.tmp.cleanup()

    def test_role_board_excludes_model_that_does_not_fit(self):
        board = self.e.role_board(self.pid)
        for role in board['roles']:
            big = next(x for x in role['ranking'] if x['model'] == 'llama3.1:70b')
            self.assertEqual(big['status'], 'excluído')
            self.assertIn('Não cabe', big['reason'])
            self.assertEqual(role['best']['model'], 'gemma3:4b')

    def test_routing_removes_model_that_does_not_fit(self):
        p = self.e.detail(self.pid)['project']
        with self.e.db() as c:
            aid = c.execute("INSERT INTO attempts(project,cycle,status,started) VALUES(?,?,?,?)",
                            (self.pid, 1, 'Executando', time.time())).lastrowid
        out = self.e._rank_by_role(p, aid, 'Especialista', [('ollama', 'llama3.1:70b'), ('ollama', 'gemma3:4b')])
        self.assertEqual(out, [('ollama', 'gemma3:4b')])

    def test_call_never_reaches_ollama_when_model_does_not_fit(self):
        with patch('engine.guarded_local_chat') as chat:
            with self.assertRaises(ProviderError) as ctx:
                self.p.call_model('ollama', 'llama3.1:70b', 'sys', 'prompt')
            chat.assert_not_called()
        self.assertEqual(ctx.exception.kind, 'memory')

    def test_pretest_skips_model_that_does_not_fit_without_calling_ollama(self):
        good = {'message': {'content': 'x' * 400}, 'done': True}
        called = []

        def fake_chat(endpoint, payload, timeout=120):
            called.append(payload['model'])
            if 'JSON' in payload['messages'][0]['content']:
                return {'message': {'content': '{"accepted": true, "reason": "r", "next": "n", "summary": "s"}'}, 'done': True}
            return good
        with patch('engine.guarded_local_chat', side_effect=fake_chat):
            self.e.start_pretest()
            for _ in range(100):
                if not self.e.pretest_state['running']:
                    break
                time.sleep(0.05)
        self.assertNotIn('llama3.1:70b', called)
        self.assertIn('gemma3:4b', called)
        self.assertTrue(any('llama3.1:70b: pulado' in line for line in self.e.pretest_state['log']))


if __name__ == '__main__':
    unittest.main()


class ProvidersAndKeys(unittest.TestCase):
    def test_kimi_and_mistral_are_gateways(self):
        import engine
        self.assertIn('kimi', engine.GATEWAYS)
        self.assertIn('mistral', engine.GATEWAYS)
        p = Providers()
        self.assertIn('kimi', p.keys)
        self.assertIn('mistral', p.keys)

    def test_keys_live_outside_program_folder_and_git(self):
        root = Path(__file__).resolve().parents[1]
        iss = (root / 'packaging' / 'installer.iss').read_text(encoding='utf-8', errors='ignore')
        self.assertNotIn('ArquitetoInfinity\\', iss.split('[UninstallDelete]')[-1] if '[UninstallDelete]' in iss else '')
        gi = (root / '.gitignore').read_text(encoding='utf-8')
        self.assertIn('*.sqlite*', gi)
