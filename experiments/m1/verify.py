"""Compare the same solutions, not solver order. Run from experiments/m1."""
from pathlib import Path
import xml.etree.ElementTree as ET
import json

assert __debug__
old = Path('../../eidos_note/java-loop')
legacy = {}
tree = json.loads((old/'binary-tree-output-v02.json').read_text())
for name, folder in [('binary-tree','out'), ('int-model','out-int')]:
    for i,line in enumerate((old/folder/'manifest.txt').read_text().splitlines()):
        command = line.split(' cmd=')[1]
        assert command == ET.parse(old/folder/f'solution-{i}.xml').find('instance').get('command')
        if name == 'binary-tree':
            assert command == tree['cases'][i]['command']
            if not i:
                assert command == tree['model']['command']
        legacy[f'{name}-{i}'] = command

api = {}
for line in Path('results/api.tsv').read_text().splitlines():
    kind,k,*rest = line.split('\t')
    if kind == 'CMD':
        command,solver,sat,source = rest
        assert k not in api and solver == 'sat4j' and sat == 'true'
        api[k] = {}
        model = k.rsplit('-',2)[0]
        file = (old if model in ('binary-tree','int-model') else Path('.'))/(model+'.als')
        assert source in file.read_text().splitlines()
        assert ET.parse(f'results/{k}.xml').find('instance').get('command') == command
        if k[:-2] in legacy:
            assert command == legacy[k[:-2]]
    else:
        label,pos,n,rows = rest
        assert kind == 'VAR' and label not in api[k]
        api[k][label] = (int(n),sorted(tuple(r.split(',')) for r in rows.split(';') if r != '[]'))
expected = {'probes':8,'fact':3,'binary-tree':2,'int-model':1}
assert set(api) == {f'{m}-{i}-{d}' for m,count in expected.items() for i in range(count) for d in range(3)}
for k,variables in api.items():
    xml = {}
    for s in ET.parse(f'results/{k}.xml').findall('instance/skolem'):
        name = s.get('label')
        assert name not in xml
        xml[name] = (len(s.findall('types/type')),sorted(tuple(a.get('label') for a in t) for t in s.findall('tuple')))
    assert variables == xml, k
for d in range(3):
    for key in ('probes-7','fact-2'):
        sk = api[f'{key}-{d}']
        assert sk['$EmptySet_g'] == (1,[])
        assert ('$EmptySet_fv' in sk) == (key == 'fact-2')
        assert any(not rows for arity,rows in sk.values())  # unsupported
    assert not api[f'probes-0-{d}'] and not api[f'probes-1-{d}']
    assert set(api[f'fact-0-{d}']) == {'$Plain_fv'}
    assert set(api[f'fact-1-{d}']) == {'$Mixed_fv','$Mixed_av'}
    assert set(api[f'probes-2-{d}']) == {'$miss_pv'}
    assert len(api[f'probes-3-{d}']) == 2
    nested = api[f'probes-4-{d}']
    if d:
        arity,rows = nested['$Nested_inner']
        assert arity == 2 and len(rows) == 2 and all(x != y for x,y in rows)
    else:
        assert not nested
    assert len(api[f'probes-5-{d}']['$SetWitness_group'][1]) == 2
    assert api[f'probes-6-{d}']['$Negative_number'] == (1,[('-1',)])
print('PASS',len(api),'SAT solutions,',sum(map(len,api.values())),'API/XML Skolems, 9 historical command comparisons')
