import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Store,sha
from genealogy import event_parents
from tracking_map import model
from standard_data import read_table
from notebooks import build_bundle
from desktop_guard import allowed_navigation,local_drop

class Genealogy(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name)/'Library')
    def tearDown(self):self.tmp.cleanup()
    def create(self,name='Madre',**kw):return self.store.create(dict(name=name,date='2026-11-01',**kw))
    def event(self,d,kind='UV-Vis',date='2026-11-01',**kw):return self.store.event(d['id'],dict(kind=kind,date=date,sample=d['samples'][0]['id'],**kw))
    def test_seed_child_and_multiple_origins(self):
        seed=self.create(synthesis_type='precursor');second=self.create('Material B',synthesis_type='general');child=self.create('Core shell',synthesis_type='general',precursor_links=[dict(record_id=seed['id'],quantity=.2,unit='mL'),dict(record_id=second['id'])])
        m=model(self.store.all(),selected=seed['id']);self.assertEqual(m['record_count'],3);self.assertEqual(next(n for n in m['nodes'] if n['id']=='r_'+child['id'])['parent'],'r_'+seed['id'])
    def test_self_cycle_unknown_and_changing_parent_date_rejected(self):
        a=self.create();b=self.create('Hija',precursor_links=[dict(record_id=a['id'])])
        for origins in ([dict(record_id=a['id'])],[dict(record_id=b['id'])],[dict(record_id='missing')]):
            with self.assertRaises(ValueError):self.store.update(a['id'],dict(precursor_links=origins))
        with self.assertRaises(ValueError):self.store.update(a['id'],dict(date='2026-11-02'))
        self.assertEqual(self.store.get(a['id'])['date'],'2026-11-01')
    def test_repeated_techniques_branch_by_sample_and_chronology(self):
        d=self.create();d=self.event(d,date='2026-11-03');later=d['events'][-1]['id'];d=self.event(d,kind='XPS');xps=d['events'][-1]['id'];d=self.event(d);first=d['events'][-1]['id'];parents=event_parents(d)
        self.assertEqual(parents[later],first);self.assertIsNone(parents[xps]);self.assertIsNone(parents[first])
        m=model(self.store.all())
        node=next(n for n in m['nodes'] if n.get('event_id')==later);self.assertEqual(node['parent'],'e_'+d['id']+'_'+first)
    def test_custom_technique_new_branch_and_separate_derivative_sample(self):
        d=self.create();d=self.event(d,kind='Raman');a=d['events'][-1]['id'];d=self.event(d,kind='Raman',branch_mode='new');b=d['events'][-1]['id'];self.assertIsNone(event_parents(d)[b]);self.assertNotEqual(a,b)
        d=self.store.sample(d['id'],dict(name='Película',parent=d['samples'][0]['id'],date='2026-11-01'));d=self.store.event(d['id'],dict(kind='Raman',sample=d['samples'][-1]['id'],date='2026-11-02'));self.assertIsNone(event_parents(d)[d['events'][-1]['id']])
    def test_child_from_characterization_node(self):
        a=self.event(self.create());event=a['events'][-1]['id'];b=self.create('Tratamiento',precursor_links=[dict(record_id=a['id'],event_id=event,sample_id=a['samples'][0]['id'])]);node=next(n for n in model(self.store.all())['nodes'] if n['id']=='r_'+b['id']);self.assertEqual(node['parent'],'e_'+a['id']+'_'+event)
    def test_free_parameters_text_units_reopen(self):
        d=self.create(extra_parameters=[dict(name='Atmósfera',value='Argón'),dict(name='Presión',value=2.5,unit='bar')]);self.assertEqual(Store(self.store.root).get(d['id'])['extra_parameters'][1]['unit'],'bar')
        with self.assertRaises(ValueError):self.create('Error',extra_parameters=[dict(name='Presión',value=float('inf'))])

class Tables(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def table(self,text,name='data.csv'):p=self.root/name;p.write_text(text);return p
    def test_shared_all_headers_replicates(self):
        s=read_table(self.table('x,A,B,N\n400,1,2,3\n410,2,3,4\n420,3,4,5'));self.assertEqual([x['label'] for x in s],['A','B','N']);self.assertEqual(s[2]['points'][-1],[420,5])
    def test_pairs_and_decimal_comma(self):
        s=read_table(self.table('A_x;A_y;B_x;B_y\n1;0,1;2;0,2\n2;0,2;3;0,3\n3;0,3;4;0,4\n4;0,4;;'),'pairs');self.assertEqual(len(s[0]['points']),4);self.assertEqual(len(s[1]['points']),3)
    def test_reject_incomplete_duplicate_formula_and_headers(self):
        for text in ('x,A\n1,1\n2,no\n3,2','x,A\n1,1\n1,2\n3,2','x,A\n1,=A1\n2,2\n3,3','x,A,A\n1,1,2\n2,2,3\n3,3,4','x,A\n1,1\n2,2,EXTRA\n3,3'):
            with self.subTest(text=text),self.assertRaises(ValueError):read_table(self.table(text))
    def test_xlsx_sheet_and_formula_rejected(self):
        try:import openpyxl
        except ImportError:self.skipTest('openpyxl sólo en entorno de escritorio')
        p=self.root/'data.xlsx';b=openpyxl.Workbook();ws=b.active;ws.title='Datos'
        for r in [['x','A','B'],[1,2,3],[2,3,4],[3,4,5]]:ws.append(r)
        b.save(p);self.assertEqual(len(read_table(p,sheet='Datos')),2);ws['B2']='=2+2';b.save(p)
        with self.assertRaises(ValueError):read_table(p)
    def test_negative_x_valid_for_general_measurements(self):
        self.assertEqual(read_table(self.table('x,A\n-3,1\n-2,2\n-1,3'))[0]['points'][0],[-3,1])

class Bundles(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name)/'Library');d=self.store.create(dict(name='Madre',date='2026-11-01'));self.d=self.store.event(d['id'],dict(kind='UV-Vis',sample=d['samples'][0]['id'],date='2026-11-01'));self.e=self.d['events'][0]['id'];self.f=self.store.file(d['id'],self.e,'UV.csv',content=b'x,A,B\n400,1,2\n410,2,3\n420,3,4')
    def tearDown(self):self.tmp.cleanup()
    def build(self):
        with patch('notebooks.shutil.which',return_value=None):return build_bundle(self.store,self.d['id'],self.e,[self.f['id']])
    def test_bundle_self_contained_versioned_and_traceable(self):
        source=self.store.filepath(self.d['id'],self.f['id']);before=sha(source);a=self.build();b=self.build();self.assertNotEqual(a['bundle'],b['bundle']);self.assertEqual(sha(source),before);self.assertEqual({f['role'] for f in a['files']},{'notebook','method','preview','manifest'})
        method=next(f for f in a['files'] if f['role']=='method');code=self.store.filepath(self.d['id'],method['id']).read_text();self.assertIn('Frame -> True',code);self.assertIn('FrameTicks -> All',code);self.assertIn('Placed[nombres, {Right, Top}]',code);self.assertIn('Black, Bold',code)
        manifest=next(f for f in a['files'] if f['role']=='manifest');m=json.loads(self.store.filepath(self.d['id'],manifest['id']).read_text());self.assertEqual(m['inputs'][0]['sha256'],self.f['sha256']);self.assertEqual(m['preview_engine'],'reserva')
    def test_working_notebook_preserves_original_and_manual_changes(self):
        out=self.build();nb=next(f for f in out['files'] if f['role']=='notebook');original=self.store.filepath(self.d['id'],nb['id']);digest=sha(original)
        working=self.store.working_notebook(self.d['id'],nb['id']);working.write_text('Análisis manual')
        self.assertEqual(self.store.working_notebook(self.d['id'],nb['id']).read_text(),'Análisis manual');self.assertEqual(sha(original),digest)
    def test_invalid_data_keeps_original_without_partial_bundle(self):
        bad=self.store.file(self.d['id'],self.e,'bad.csv',content=b'x,A\n1,no\n2,2\n3,3');count=len(self.store.get(self.d['id'])['files'])
        with self.assertRaises(ValueError):build_bundle(self.store,self.d['id'],self.e,[bad['id']])
        self.assertEqual(len(self.store.get(self.d['id'])['files']),count)
    def test_data_must_belong_to_selected_event(self):
        d=self.store.event(self.d['id'],dict(kind='PL coloide',sample=self.d['samples'][0]['id'],date='2026-11-02'))
        with self.assertRaises(ValueError):build_bundle(self.store,d['id'],d['events'][-1]['id'],[self.f['id']])

class Navigation(unittest.TestCase):
    def test_no_file_or_remote_navigation(self):
        origin='http://127.0.0.1:8765/'
        for uri in ('file:///tmp/test.txt','https://example.org','javascript:alert(1)','http://127.0.0.1:8765/api/download','http://127.0.0.1:8766/'):
            self.assertFalse(allowed_navigation(uri,origin))
        for uri in (origin,'about:blank','about:srcdoc'):self.assertTrue(allowed_navigation(uri,origin))
    def test_drop_local_unicode_file_and_refuse_remote_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'medición A.txt';p.write_text('data');self.assertEqual(local_drop([p.as_uri()]),(p,))
            for uri in ('file://remote/tmp/data',Path(tmp).as_uri()):
                with self.assertRaises(ValueError):local_drop([uri])

class WolframNotebook(unittest.TestCase):
    @unittest.skipUnless(__import__('os').environ.get('BITACORA_TEST_WOLFRAM')=='1','Integración Wolfram explícita')
    def test_generated_and_fallback_input_cells_evaluate(self):
        import subprocess
        from notebooks import input_cell,wl
        with tempfile.TemporaryDirectory() as tmp:
            s=Store(Path(tmp)/'Library');d=s.create(dict(name='Notebook QA',date='2026-11-04'));d=s.event(d['id'],dict(kind='UV-Vis',sample=d['samples'][0]['id'],date='2026-11-04'));event=d['events'][0]['id'];f=s.file(d['id'],event,'UV.csv',content=b'x,A,B,N\n400,1,2,3\n410,2,3,4\n420,3,4,5')
            out=build_bundle(s,d['id'],event,[f['id']]);self.assertEqual(out['preview_engine'],'wolfram')
            nb=next(f for f in out['files'] if f['role']=='notebook');script=Path(tmp)/'check.wls'
            # También se comprueba el NB de reserva, sin depender de los cuadros del kernel.
            fallback=Path(tmp)/'fallback.nb';method=next(f for f in out['files'] if f['role']=='method');code=s.filepath(d['id'],method['id']).read_text();fallback.write_text('Notebook[{'+input_cell(code)+'}]')
            script.write_text('nb=Get['+wl(str(s.filepath(d['id'],nb['id'])))+'];held=ToExpression[nb[[1,3,1,1]],StandardForm,HoldComplete];ReleaseHold[held];If[Dimensions[datos]!={3,3,2}||!MatchQ[grafico,_Legended],Quit[2]];Clear[datos,grafico];nb=Get['+wl(str(fallback))+'];held=ToExpression[nb[[1,1,1,1]],StandardForm,HoldComplete];ReleaseHold[held];If[Dimensions[datos]!={3,3,2}||!MatchQ[grafico,_Legended],Quit[3]];Print["NB_OK"];')
            result=subprocess.run(['WolframKernel','-script',str(script)],capture_output=True,text=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr);self.assertIn('NB_OK',result.stdout)
