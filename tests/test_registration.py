import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Store
from registration import register,activity_types
from tracking_map import model,render
from canvas_layout import read,save


class Registration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name)/'Library');self.n=0
        self.mother=self.store.create(dict(name='CsPbBr3-01nov26-Madre',date='2026-11-01',compound='CsPbBr3',synthesis_type='general'))
    def tearDown(self):self.tmp.cleanup()
    def payload(self,activity='caracterizacion',**fields):
        self.n+=1
        return dict(request_id=f'QA-request-{self.n:08d}',activity=activity,mode='new',fields=dict(name='CsPbBr3-02nov26-Ensayo',compound='CsPbBr3',date='2026-11-02',kind='UV-Vis',observations='Observación principal',**fields),origin=dict(mode='registered',record_id=self.mother['id'],sample_id=self.mother['samples'][0]['id']))
    def test_new_synthesis_and_template_commit_together(self):
        p=self.payload('sintesis');p['origin']={'mode':'none'};before=len(self.store.templates());result=register(self.store,p)
        self.assertEqual(len(self.store.templates()),before+1);template=next(t for t in self.store.templates() if t['id']==result['template_id'])
        self.assertEqual(template['name'],result['record']['name']);self.assertEqual(template['activity_type'],'sintesis');self.assertNotIn('date',template)
    def test_idempotent_retry_does_not_duplicate_record_or_template(self):
        p=self.payload();a=register(self.store,p);b=register(self.store,copy.deepcopy(p));self.assertEqual(a['event_id'],b['event_id']);self.assertTrue(b['repeated']);self.assertEqual(len(self.store.get(self.mother['id'])['events']),1)
    def test_from_template_new_date_and_source_no_observation_reuse(self):
        p=self.payload();a=register(self.store,p);next_payload=self.payload();next_payload.update(mode='template',template_id=a['template_id']);next_payload['fields']={'date':'2026-11-04','name':'CsPbBr3-04nov26-UV','kind':'UV-Vis'};before=len(self.store.templates());b=register(self.store,next_payload)
        self.assertEqual(len(self.store.templates()),before);e=b['record']['events'][-1];self.assertEqual(e['date'],'2026-11-04');self.assertFalse(e.get('observations'));self.assertEqual(e['template_id'],a['template_id'])
    def test_stale_template_revision_is_rejected(self):
        a=register(self.store,self.payload());t=next(t for t in self.store.templates() if t['id']==a['template_id']);old=t['_revision'];t['conditions']='Nuevo protocolo';self.store.template(t)
        p=self.payload();p.update(mode='template',template_id=t['id'],template_revision=old)
        with self.assertRaises(ValueError):register(self.store,p)
    def test_wrong_template_category_rejected(self):
        a=register(self.store,self.payload());p=self.payload('sintesis');p.update(mode='template',template_id=a['template_id'])
        with self.assertRaises(ValueError):register(self.store,p)
    def test_missing_origin_does_not_create_partial_template(self):
        p=self.payload();p['origin']={'mode':'none'};before=len(self.store.templates())
        with self.assertRaises(ValueError):register(self.store,p)
        self.assertEqual(len(self.store.templates()),before);self.assertEqual(self.store.get(self.mother['id'])['events'],[])
    def test_external_as_received_note_and_supplier(self):
        p=self.payload();p['origin']=dict(mode='as_received',name='Material externo',note='Muestra comercial sin síntesis previa.',supplier='Sigma Aldrich');r=register(self.store,p)
        self.assertNotEqual(r['record_id'],self.mother['id']);self.assertEqual(r['record']['origin_mode'],'as_received');self.assertEqual(r['record']['supplier'],'Sigma Aldrich');self.assertEqual(r['record']['events'][0]['origin_mode'],'as_received');self.assertFalse(r['record'].get('precursor_links'))
    def test_as_received_requires_note(self):
        p=self.payload();p['origin']={'mode':'as_received','note':''};before=len(self.store.all())
        with self.assertRaises(ValueError):register(self.store,p)
        self.assertEqual(len(self.store.all()),before)
    def test_purification_output_then_uv_and_grid_then_tem(self):
        wash=self.payload('purificacion');wash['fields']['kind']='Lavado';w=register(self.store,wash)
        source=dict(mode='registered',record_id=w['record_id'],sample_id=w['sample_id'])
        p=self.payload();p['origin']=source;p['fields']['date']='2026-11-03';uv=register(self.store,p)
        p=self.payload();p['origin']=source;p['fields']['date']='2026-11-04';uv2=register(self.store,p)
        p=self.payload('preparacion_muestra');p['origin']=source;p['fields'].update(date='2026-11-04',kind='Rejilla TEM');grid=register(self.store,p)
        p=self.payload();p['origin']=dict(mode='registered',record_id=grid['record_id'],sample_id=grid['sample_id']);p['fields'].update(date='2026-11-05',kind='TEM');tem=register(self.store,p)
        nodes={n['id']:n for n in model(self.store.all())['nodes']};rid=self.mother['id'];key=lambda event:'e_'+rid+'_'+event
        self.assertEqual(nodes['s_'+rid+'_'+w['sample_id']]['parent'],key(w['event_id']))
        self.assertEqual(nodes[key(uv['event_id'])]['parent'],'s_'+rid+'_'+w['sample_id']);self.assertEqual(nodes[key(uv2['event_id'])]['parent'],key(uv['event_id']))
        self.assertEqual(nodes[key(tem['event_id'])]['parent'],'s_'+rid+'_'+grid['sample_id'])
    def test_followup_after_selected_activity(self):
        a=register(self.store,self.payload());p=self.payload('otro');p['custom_kind']='Secado';p['origin']['event_id']=a['event_id'];r=register(self.store,p)
        node=next(n for n in model(self.store.all())['nodes'] if n.get('event_id')==r['event_id']);self.assertEqual(node['parent'],'e_'+self.mother['id']+'_'+a['event_id'])
    def test_custom_type_only_persists_after_valid_registration(self):
        p=self.payload('otro');p['custom_kind']='Intercambio de ligandos';p['fields']['date']='2026-10-01'
        with self.assertRaises(ValueError):register(self.store,p)
        self.assertFalse(any(a['label']=='Intercambio de ligandos' for a in activity_types(self.store)))
        p['fields']['date']='2026-11-02';r=register(self.store,p);self.assertTrue(any(a['id']=='custom:Intercambio de ligandos' for a in activity_types(Store(self.store.root))))
        self.assertEqual(next(t for t in self.store.templates() if t['id']==r['template_id'])['activity_type'],'custom:Intercambio de ligandos')
    def test_invalid_parameter_cannot_commit_template_or_activity(self):
        p=self.payload();p['fields']['parameters']={'inyeccion_s':float('inf')};before=len(self.store.templates())
        with self.assertRaises(ValueError):register(self.store,p)
        self.assertEqual(len(self.store.templates()),before);self.assertEqual(self.store.get(self.mother['id'])['events'],[])
    def test_synthesis_seed_relation_from_event(self):
        a=register(self.store,self.payload());p=self.payload('sintesis');p['fields']['date']='2026-11-03';p['origin']['event_id']=a['event_id'];child=register(self.store,p)
        self.assertEqual(child['record']['precursor_links'][0]['event_id'],a['event_id']);self.assertNotEqual(child['record_id'],self.mother['id'])
    def test_map_includes_observation_and_safe_json(self):
        p=self.payload();p['fields']['observations']='</script><script>bad()</script> α';r=register(self.store,p)
        output=render(self.store.all());self.assertIn('canvasViewport',output['html']);self.assertNotIn('<script>bad()',output['html']);self.assertIn('bitacora-map-layout',output['html']);self.assertIn("connect-src 'none'",output['html'])
    def test_cs_batch_consumption_preserved_in_canvas_registration(self):
        stock=self.store.create(dict(date='2026-11-01',synthesis_type='cs_oleato'))
        p=self.payload('sintesis');p['origin'].update(record_id=stock['id'],sample_id=stock['samples'][0]['id']);p['fields'].update(synthesis_type='nanoparticulas',parameters={'volumen_Cs_mL':.4});r=register(self.store,p)
        self.assertEqual(r['record']['cs_oleate_batch_id'],stock['id']);self.assertAlmostEqual(self.store.lineage(self.store.get(stock['id']))['balance_ml'],19.6)


class CanvasLayout(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name))
    def tearDown(self):self.tmp.cleanup()
    def test_positions_and_camera_roundtrip_without_changing_records(self):
        before=self.store.all();initial=read(self.store);layout=save(self.store,'board',dict(initial,positions={'r_a':{'x':200,'y':-40}},camera={'x':20,'y':30,'scale':.85}));self.assertEqual(read(Store(self.store.root)),layout);self.assertEqual(self.store.all(),before)
        with self.assertRaises(ValueError):save(self.store,'board',initial)
    def test_invalid_layout_rejected(self):
        for layout in [dict(_revision=0,positions={'r_a':{'x':float('nan'),'y':0}}),dict(_revision=0,positions={},camera={'x':0,'y':0,'scale':0}),dict(_revision=0,positions={'<script>':{'x':0,'y':0}})]:
            with self.assertRaises(ValueError):save(self.store,'board',layout)
