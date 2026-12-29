"""Executable design table for solve, not the production codec."""
from itertools import product
from pathlib import Path
import json
from jsonschema import Draft202012Validator

assert __debug__
schema = json.loads(Path('../../spec/testera-output-v02.schema.json').read_text())
v = Draft202012Validator(schema)
case = json.loads(Path('../../eidos_note/java-loop/binary-tree-output-v02.json').read_text())['cases'][0]
def doc(cases):
    return dict(format='testera-output',version='0.2',cases=cases)

def accepts(r, exitcode, limit, *, observed):
    n,s,c = r['caseCount'],r['search'],r['completion']
    if s != observed:
        return False
    if type(n) is not int or not 0 <= n <= limit:
        return False
    if 'data' in r and 'partialData' in r:
        return False
    key = 'data' if c == 'exhausted' else ('partialData' if n else None)
    if set(r) & {'data','partialData'} != ({key} if key else set()):
        return False
    if key and (not v.is_valid(r[key]) or len(r[key]['cases']) != n):
        return False
    if s not in ('sat','unsat','unknown') or (n and s != 'sat'):
        return False
    if c in ('exhausted','case_limit'):
        if exitcode != 0 or 'error' in r:
            return False
        if c == 'case_limit':
            return n == limit and n > 0
        return n < limit and s == ('sat' if n else 'unsat')
    if exitcode != 2 or n == limit:
        return False
    error = r.get('error',{})
    code,stage = error.get('code'),error.get('stage')
    stages = {
        'INVALID_INPUT': {'input'}, 'ACCESS_DENIED': {'input'},
        'COMMAND_NOT_FOUND': {'select'}, 'STALE_MODEL': {'select'},
        'MODEL_PARSE_ERROR': {'parse'}, 'ISOLATION_UNAVAILABLE': {'isolation'},
        'EXTRACTION_ERROR': {'extract'}, 'CONTRACT_VIOLATION': {'validate'},
        'SOLVER_ERROR': {'solve'}, 'UNSUPPORTED_FEATURE': {'parse','extract'},
        'OUTPUT_LIMIT': {'serialize'}, 'WORKER_FAILED': {'solve'},
        'TIMEOUT': {'input','parse','select','solve','extract','validate','serialize','isolation'}
    }
    if stage not in stages.get(code,set()):
        return False
    if c == 'timeout':
        if code != 'TIMEOUT':
            return False
        if stage in ('validate','serialize'):
            return s in ('sat','unsat')
        if stage == 'extract':
            return s == 'sat'
        if stage == 'solve':
            return s in ('unknown','sat')
        return s == 'unknown'
    if c == 'output_limit':
        return s == 'sat' and code == 'OUTPUT_LIMIT'
    if c == 'error':
        if code in ('INVALID_INPUT','COMMAND_NOT_FOUND','MODEL_PARSE_ERROR','STALE_MODEL','ACCESS_DENIED','ISOLATION_UNAVAILABLE'):
            return s == 'unknown'
        if code == 'EXTRACTION_ERROR':
            return s == 'sat'
        if code == 'UNSUPPORTED_FEATURE':
            return s == ('unknown' if stage == 'parse' else 'sat')
        if code in ('WORKER_FAILED','SOLVER_ERROR'):
            return s != 'unsat'
        return code == 'CONTRACT_VIOLATION' and n == 0 and s in ('sat','unsat')
    return False

# Independent examples, including first-case failure and a post-UNSAT failure.
examples = [
 ('unsat','exhausted',0,'data',0,None), ('sat','exhausted',1,'data',0,None),
 ('sat','case_limit',1,'partialData',0,None),
 ('sat','output_limit',0,None,2,'OUTPUT_LIMIT'), ('sat','output_limit',1,'partialData',2,'OUTPUT_LIMIT'),
 ('unknown','timeout',0,None,2,'TIMEOUT'), ('sat','timeout',0,None,2,'TIMEOUT'),
 ('sat','timeout',1,'partialData',2,'TIMEOUT'), ('unknown','error',0,None,2,'ISOLATION_UNAVAILABLE'),
 ('sat','error',0,None,2,'EXTRACTION_ERROR'), ('sat','error',1,'partialData',2,'SOLVER_ERROR'),
 ('unsat','error',0,None,2,'CONTRACT_VIOLATION'),
 ('sat','error',0,None,2,'CONTRACT_VIOLATION'),
 ('sat','error',0,None,2,'UNSUPPORTED_FEATURE')]
bad = 0
for s,c,n,k,status,code in examples:
    limit = 1 if c=='case_limit' else 2
    r = dict(search=s,completion=c,caseCount=n)
    if code:
        r['error'] = {'code':code,'stage':{
            'TIMEOUT':'solve','ISOLATION_UNAVAILABLE':'isolation','OUTPUT_LIMIT':'serialize',
            'EXTRACTION_ERROR':'extract','SOLVER_ERROR':'solve','CONTRACT_VIOLATION':'validate',
            'UNSUPPORTED_FEATURE':'extract'}[code]}
    for data,partial,rc in product([None,[],[case]],[None,[],[case]],[0,2]):
        item = r.copy()
        if data is not None:
            item['data'] = doc(data)
        if partial is not None:
            item['partialData'] = doc(partial)
        expected = rc == status and data == ([case]*n if k=='data' else None) and partial == ([case]*n if k=='partialData' else None)
        assert accepts(item,rc,limit,observed=s) == expected, item
        bad += not expected
print('PASS',len(examples),'positive,',bad,'negative payload/exit combinations')
for s,code,stage,n in [
    ('sat','CONTRACT_VIOLATION','validate',1),
    ('unknown','CONTRACT_VIOLATION','validate',0),
    ('sat','UNSUPPORTED_FEATURE','parse',1),
    ('unknown','UNSUPPORTED_FEATURE','extract',0),
    ('unknown','EXTRACTION_ERROR','extract',0),
    ('sat','INVALID_INPUT','input',0),
    ('unsat','SOLVER_ERROR','solve',0),
    ('sat','SOLVER_ERROR','validate',1),
    ('sat','TIMEOUT','solve',0),
    ('sat','EXTRACTION_ERROR','extract',True)]:
    item = dict(search=s,completion='error',caseCount=n,error=dict(code=code,stage=stage))
    if n:
        item['partialData'] = doc([case])
    assert not accepts(item,2,2,observed=s),item
print('PASS 10 additional state/code/stage/count mutations')
for stage in ('validate','serialize'):
    r = dict(search='unsat',completion='timeout',caseCount=0,error=dict(code='TIMEOUT',stage=stage))
    assert accepts(r,2,2,observed='unsat')
    for wrong in ('sat','unknown'):
        assert not accepts(dict(r,search=wrong),2,2,observed='unsat')
        assert not accepts(r,2,2,observed=wrong)
    assert not accepts(dict(r,data=doc([])),2,2,observed='unsat')
    assert not accepts(dict(r,caseCount=1,partialData=doc([case])),2,2,observed='unsat')
    assert not accepts(r,0,2,observed='unsat')
print('PASS 2 post-UNSAT timeouts, 14 negative checks against observed search')
