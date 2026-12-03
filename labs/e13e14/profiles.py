"""Reuse the reviewed E11/E12 profiles without changing source commit identities."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'labs/e11e12'), str(ROOT/'labs/e8e10'), str(ROOT/'labs/e11e12/vendor'), '/app']
import lab
import pipeline


def select(name, project):
    if name == 'teaching':
        return lab, ('main.o', 'helper.o'), 'Makefile'
    if name == 'fzy':
        import fzy_profile
        return fzy_profile, fzy_profile.TARGETS, 'Makefile'
    if name == 'lua-a11':
        import lua_profile
        return lua_profile, lua_profile.targets(project), 'makefile'
    raise pipeline.Failure('UNSUPPORTED_PROJECT', 'Unknown project profile')
