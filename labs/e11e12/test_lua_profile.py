"""Exercise the archive dependency and stamp controls without A11 credentials."""
from pathlib import Path
import tempfile
import unittest

from lab import commit, run
import lua_profile as lua


class LuaArchiveTest(unittest.TestCase):
    def test_archive_members_repair_and_stale_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root/'source'; p.mkdir()
            (p/'makefile').write_text('a: liblua.a\nliblua.a: lauxlib.o\n\tar rc $@ $?\n\tranlib $@\n'
                'lauxlib.o: lauxlib.c\nclean:\n\trm -f *.o liblua.a\n')
            (p/'lauxlib.c').write_text('#include "lbuild.h"\nconst char *luaL_buildstamp(void){return STAMP;}\n')
            (p/'lbuild.h').write_text('#define STAMP "STAMP-1"\n')
            (p/'lua.c').write_text('#error The CLI is not part of the archive\n')
            run(['git','init'],p)
            run(['git','config','user.name','Fixture'],p)
            run(['git','config','user.email','fixture@localhost'],p)
            commit(p,'independent small archive')
            report=lua.scan(p)
            self.assertEqual(report['findings'],[{'type':'MISSING','target':'lauxlib.o','dependency':'lbuild.h'}])
            with self.assertRaisesRegex(ValueError,'STALE_REPORT'):
                lua.patch(p,{**report,'commit':'invalid'})
            candidate=root/'candidate.patch'; candidate.write_text(lua.patch(p,report)[0])
            verdict=lua.validate(p,candidate,root/'validation')
            self.assertTrue(verdict['accepted'],verdict)
            self.assertEqual(verdict['stamp_probe']['before']['incremental'],'STAMP-1')
            self.assertEqual(verdict['stamp_probe']['after']['incremental'],'STAMP-2')
            self.assertEqual(lua.scan(p)['findings'],[])
