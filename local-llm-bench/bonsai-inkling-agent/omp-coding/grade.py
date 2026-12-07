"""Held-out functional checks. Run against an archived candidate, outside its OMP session."""
import copy
from datetime import date
import importlib.util
import json
from pathlib import Path
import sys


def load(p):
    spec=importlib.util.spec_from_file_location('candidate',p);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod


def repair(base):
    fn=load(base/'worklog.py').minutes;mon=date(2026,11,23)
    def r(id='A',rev=1,who='kim',at='2026-11-23T12:00:00+09:00',s=60,deleted=False):return dict(id=id,revision=rev,who=who,started=at,seconds=s,deleted=deleted)
    return evaluate(fn,[('KST_start',[r(at='2026-11-22T15:00:00+00:00')],1),('KST_end',[r(at='2026-11-29T15:00:00+00:00')],0),('before_end',[r(at='2026-11-29T14:59:59+00:00')],1),('largest_revision',[r(rev=3,s=300),r(rev=1,s=600),r(rev=2,s=900)],5),('latest_owner_changed',[r(),r(rev=2,who='lee')],0),('latest_moved_outside',[r(),r(rev=2,at='2026-11-30T10:00:00+09:00')],0),('deleted_latest',[r(rev=2,deleted=True),r()],0),('reinstated',[r(deleted=True),r(rev=2,s=120)],2),('duplicate_and_floor_once',[r(s=45),r(s=45),r(id='B',s=45)],1),('empty',[],0)],lambda x:fn(x,'kim',mon))


def build(base):
    fn=load(base/'dispatch.py').schedule
    cases=[('future_lower_id',[('b',2,[]),('z',1,[]),('a',1,['b'])],2,{'b':(0,2),'z':(0,1),'a':(2,3)}),('simultaneous_finish',[('a',2,[]),('b',2,[]),('c',3,['b']),('e',1,['a']),('d',2,['a','b'])],2,{'a':(0,2),'b':(0,2),'c':(2,5),'d':(2,4),'e':(4,5)}),('serial_tie',[('z',1,[]),('a',2,[]),('b',2,['a'])],1,{'a':(0,2),'b':(2,4),'z':(4,5)}),('backfill',[('a',4,[]),('b',1,[]),('c',2,['b']),('d',1,['c']),('z',1,['a','d'])],2,{'a':(0,4),'b':(0,1),'c':(1,3),'d':(3,4),'z':(4,5)}),('missing',[('a',1,['x'])],1,ValueError),('partial_cycle',[('z',1,[]),('a',1,['b']),('b',1,['a'])],2,ValueError),('self_cycle',[('a',1,['a'])],1,ValueError),('invalid_slots',[],0,ValueError),('empty',[],3,{}),('many_slots',[('b',1,['a']),('a',4,[])],6,{'a':(0,4),'b':(4,5)})]
    return evaluate(fn,[(n,(j,s),ans) for n,j,s,ans in cases],lambda x:fn(*x))


def evaluate(fn,cases,invoke):
    result={}
    for n,arg,expected in cases:
        original=copy.deepcopy(arg)
        try:
            v=invoke(arg);ok=v==expected
        except Exception as e:v=f'{type(e).__name__}: {e}';ok=isinstance(expected,type) and isinstance(e,expected)
        result[n]=dict(pass_=bool(ok and arg==original),actual=v)
    return result

if __name__=='__main__':
    base=Path(sys.argv[2]);kind=sys.argv[1]
    try:print(json.dumps({'checks':{'repair':repair,'build':build}[kind](base)},ensure_ascii=False))
    except Exception as e:print(json.dumps({'missing_or_invalid':repr(e),'checks':{}}))
