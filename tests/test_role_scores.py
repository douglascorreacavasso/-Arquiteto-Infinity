# -*- coding: utf-8 -*-
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import role_scores as rs
from engine import Engine, Providers


def seed(engine, pid, rows):
    """rows: (role, model, status, seconds, error, content, attempt_status)"""
    with engine.db() as c:
        base = (c.execute("SELECT MAX(cycle) FROM attempts WHERE project=?", (pid,)).fetchone()[0] or 0) + 1
        for i, (role, model, status, secs, error, content, astatus) in enumerate(rows):
            aid = c.execute("INSERT INTO attempts(project,cycle,status,started,finished,reason) VALUES(?,?,?,?,?,?)",
                            (pid, base + i, astatus, 1.0, 2.0, '')).lastrowid
            mid = None
            if content is not None:
                mid = c.execute("INSERT INTO messages(project,attempt,role,provider,model,content,created,duration) VALUES(?,?,?,?,?,?,?,?)",
                                (pid, aid, role, 'ollama', model, content, 1.0, secs)).lastrowid
            row = c.execute("SELECT id FROM agent_sessions WHERE project=? AND role=?", (pid, role)).fetchone()
            sid = row[0] if row else c.execute("INSERT INTO agent_sessions(project,role,opened) VALUES(?,?,?)", (pid, role, 1.0)).lastrowid
            c.execute("""INSERT INTO provider_calls(project,attempt,session,role,provider,model,status,started,finished,error,prompt,system,message)
                         VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                      (pid, aid, sid, role, 'ollama', model, status, 100.0, 100.0 + secs, error, '', '', mid))


GOOD = 'x' * 400


class RoleScoresTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.providers = Providers()
        self.providers.configure({'local_models': ['gemma3:4b', 'nidum:2b', 'llama3.1:70b', 'novo:7b']})
        self.e = Engine(Path(self.tmp.name) / 'db.sqlite3', providers=self.providers)
        self.pid = self.e.create('P', 'Objetivo', 3)

    def tearDown(self):
        self.e.close() if hasattr(self.e, 'close') else None
        self.tmp.cleanup()

    def test_empty_and_short_answers_do_not_count_as_good(self):
        # Caso real: nidum-2b respondia em < 1 s, mas vazio ou curto; gemma3:4b respondia bem em 20 s.
        seed(self.e, self.pid,
             [('Especialista', 'gemma3:4b', 'Respondido', 20, '', GOOD, 'Validado')] * 4 +
             [('Especialista', 'nidum:2b', 'Respondido', 1, '', 'ok', 'Validado')] * 3 +
             [('Especialista', 'nidum:2b', 'Falhou', 1, 'Resposta vazia', None, 'Falhou')] * 2)
        with self.e.db() as c:
            ranked = rs.rank_role(c, 'Especialista', ['nidum:2b', 'gemma3:4b'])
        self.assertEqual(ranked[0]['model'], 'gemma3:4b')
        nidum = next(x for x in ranked if x['model'] == 'nidum:2b')
        self.assertEqual(nidum['status'], 'excluído')
        self.assertIn('vazias, curtas ou JSON inválido', nidum['reason'])
        self.assertIn('4/4 respostas úteis', ranked[0]['reason'])

    def test_stats_are_per_role(self):
        # Bom como Planejador, ruim como Revisor (JSON inválido): notas separadas.
        seed(self.e, self.pid,
             [('Planejador', 'nidum:2b', 'Respondido', 2, '', GOOD, 'Validado')] * 3 +
             [('Revisor', 'nidum:2b', 'Falhou', 1, 'Parecer inválido: JSON incompleto', None, 'Falhou')] * 3 +
             [('Revisor', 'gemma3:4b', 'Respondido', 5, '', '{"accepted":true}', 'Validado')] * 3)
        with self.e.db() as c:
            plan = rs.rank_role(c, 'Planejador', ['gemma3:4b', 'nidum:2b'])
            rev = rs.rank_role(c, 'Revisor', ['gemma3:4b', 'nidum:2b'])
        self.assertEqual(plan[0]['model'], 'nidum:2b')
        self.assertEqual(rev[0]['model'], 'gemma3:4b')
        self.assertEqual(rev[-1]['status'], 'excluído')

    def test_pretest_counts_when_no_history_and_heavy_unknown_goes_down(self):
        with self.e.db() as c:
            rs.record_pretest(c, 'novo:7b', 'analise', True, 12.0, 500, '500 caracteres')
            ranked = rs.rank_role(c, 'Especialista', ['llama3.1:70b', 'novo:7b'],
                                  profiles={'llama3.1:70b': {'weight': 'Muito pesado'}, 'novo:7b': {'weight': 'Médio'}})
        self.assertEqual(ranked[0]['model'], 'novo:7b')
        self.assertEqual(ranked[0]['status'], 'pré-testado')
        self.assertIn('pré-teste', ranked[0]['reason'])
        self.assertIn('muito pesado', ranked[1]['reason'])

    def test_evaluate_pretest(self):
        from engine import parse_review
        self.assertEqual(rs.evaluate_pretest('analise', '', parse_review)[0], False)
        self.assertEqual(rs.evaluate_pretest('analise', 'curto', parse_review)[0], False)
        self.assertEqual(rs.evaluate_pretest('analise', GOOD, parse_review)[0], True)
        ok_json = '{"accepted": true, "reason": "r", "next": "n", "summary": "s"}'
        self.assertEqual(rs.evaluate_pretest('revisao', ok_json, parse_review)[0], True)
        self.assertEqual(rs.evaluate_pretest('revisao', '{"accepted":', parse_review)[0], False)

    def test_role_board_and_routing_use_role_ranking(self):
        seed(self.e, self.pid,
             [('Especialista', 'gemma3:4b', 'Respondido', 20, '', GOOD, 'Validado')] * 3 +
             [('Especialista', 'nidum:2b', 'Falhou', 1, 'Resposta vazia', None, 'Falhou')] * 3)
        board = self.e.role_board(self.pid)
        roles = {r['role']: r for r in board['roles']}
        self.assertEqual(roles['Especialista']['best']['model'], 'gemma3:4b')
        self.assertTrue(roles['Especialista']['best']['reason'])
        p = self.e.detail(self.pid)['project']
        with self.e.db() as c:
            aid = c.execute("INSERT INTO attempts(project,cycle,status,started) VALUES(?,?,?,?)", (self.pid, 999, 'Executando', time.time())).lastrowid
        choices = [('ollama', m) for m in self.providers.local_models]
        ranked = self.e._rank_by_role(p, aid, 'Especialista', choices)
        self.assertEqual(ranked[0], ('ollama', 'gemma3:4b'))
        with self.e.db() as c:
            row = c.execute("SELECT policy FROM routing_decisions WHERE attempt=?", (aid,)).fetchone()
        self.assertEqual(row['policy'], 'papel')

    def test_remove_local_model(self):
        self.e.remove_local_model('llama3.1:70b')
        self.assertNotIn('llama3.1:70b', self.providers.local_models)
        with self.assertRaises(ValueError):
            self.e.remove_local_model('inexistente')

    def test_pretest_runs_in_background_and_records(self):
        answers = {'analise': {'message': {'content': GOOD}, 'done': True},
                   'revisao': {'message': {'content': '{"accepted": true, "reason": "r", "next": "n", "summary": "s"}'}, 'done': True}}

        def fake_chat(endpoint, payload, timeout=120):
            kind = 'revisao' if 'JSON' in payload['messages'][0]['content'] else 'analise'
            return answers[kind]
        with patch('engine.guarded_local_chat', side_effect=fake_chat):
            self.e.start_pretest(['gemma3:4b'])
            limite = time.monotonic() + 60  # runner Windows é lento (SQLite); antes eram 5 s fixos
            while self.e.pretest_state['running'] and time.monotonic() < limite:
                time.sleep(0.05)
        self.assertFalse(self.e.pretest_state['running'])
        self.assertEqual(self.e.pretest_state['done'], 2)
        with self.e.db() as c:
            res = rs.pretest_results(c)
        self.assertTrue(res['gemma3:4b']['analise']['ok'])
        self.assertTrue(res['gemma3:4b']['revisao']['ok'])


if __name__ == '__main__':
    unittest.main()
