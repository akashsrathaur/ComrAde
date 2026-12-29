from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
from datetime import datetime, timedelta
import os

from comrade.memory.store import create_fact_store,LocalFactStore
from comrade.memory.indexed import ranked
from comrade.scheduler import Scheduler


class PhaseFive(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"facts.jsonl"
        env=patch.dict(os.environ,{"COMRADE_HOME":tmp.name,"COMRADE_WORKSPACE":tmp.name})
        env.start()
        self.addCleanup(env.stop)

    def store(self):
        return create_fact_store("local",path=self.path)

    def test_restart_and_delete(self):
        old=LocalFactStore(self.path)
        old.add("Browser preference Firefox",source="user",trust="trusted")
        old.add("Browser preference other",trust="untrusted")
        db=self.store()
        self.assertEqual(db.count(),2)
        self.assertTrue(self.path.exists())
        for i in range(8):
            db.add(f"Favorite shade {i}")
        reopened=self.store()
        result=ranked(reopened.list(),"Which browser?",5)
        self.assertEqual([f.text for f in result],["Browser preference Firefox"])
        epoch=db.epoch()
        self.assertFalse(db.revise(1,"wrong"))
        self.assertTrue(db.revise(1,result[0].text))
        self.assertFalse(db.add("Browser preference Firefox",expected_epoch=epoch))
        self.assertFalse(self.path.exists())
        self.assertNotIn(b"Firefox",db.path.read_bytes())
        self.assertFalse(ranked(self.store().list(),"browser",5))

    def test_expiry(self):
        db=self.store()
        db.add("old")
        self.assertTrue(db.revise(1,"old","new",1))
        with patch("time.time",return_value=9999999999):
            self.assertFalse(self.store().list())

    def test_bad_import(self):
        self.path.write_text('{"text":"first"}\ninvalid')
        with self.assertRaises(ValueError):
            self.store()
        self.assertIn("first",self.path.read_text())
        self.path.write_text('{"text":"first"}')
        self.assertEqual(self.store().count(),1)

    def test_crash_recovery(self):
        path=self.path.with_suffix(".db")
        s=Scheduler(path)
        due=datetime.now()+timedelta(seconds=20)
        job=s.add("Write receipt",due.isoformat(),True,"task")
        record=s.claim_due(due.timestamp())[0]
        s.checkpoint(job,record[2],"started file_write")
        reopened=Scheduler(path)
        self.assertFalse(reopened.claim_due(due.timestamp()+90000))
        self.assertEqual(reopened.runs()[0][3],"started file_write")
        self.assertTrue(reopened.resolve(job,record[2]))
        self.assertFalse(reopened.claim_due(due.timestamp()))
        self.assertEqual(len(reopened.claim_due(due.timestamp()+90000)),1)

    def test_replay_preview_and_validation(self):
        from comrade.tools.advanced import SkillRunTool
        from comrade.tools.file_ops import FileWriteTool
        from comrade.tools.skill_tools import SkillManageTool
        skill=SkillManageTool()
        step={"tool_name":"file_write","arguments_template":'{"path":"memo.txt","content":"$input.body"}'}
        self.assertTrue(skill.execute("create","memo",steps=[step]).success)
        consent=Mock(return_value=True)
        run=SkillRunTool([FileWriteTool()],consent)
        self.assertFalse(run.execute("memo").success)
        self.assertTrue(run.execute("memo",inputs={"body":"hello"}).success)
        file=self.path.parent/"memo.txt"
        self.assertEqual(file.read_text(),"hello")
        self.assertIn("hello",consent.call_args_list[0].args[0])
        consent.return_value=False
        self.assertFalse(run.execute("memo",inputs={"body":"change"}).success)
        self.assertEqual(file.read_text(),"hello")
        consent.return_value=True
        skill.execute("create","bad",steps=[step,{"tool_name":"click"}])
        self.assertFalse(run.execute("bad",inputs={"body":"change"}).success)
        self.assertEqual(file.read_text(),"hello")

    def test_save_and_replay(self):
        from comrade.tools.replay import command
        from comrade.tools.file_ops import FileWriteTool
        from comrade.tools.skill_tools import SkillManageTool
        session=Mock(last_steps=[("file_write",{"path":"a.txt","content":"private"})])
        session.agent._tools=[FileWriteTool()]
        session.confirm.return_value=True
        command(session,"/skill save note")
        self.assertNotIn("private",SkillManageTool().execute("load","note").content)
        command(session,'/skill run note {"1_path":"other.txt","1_content":"new"}')
        self.assertEqual((self.path.parent/"other.txt").read_text(),"new")
