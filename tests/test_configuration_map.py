import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Store
from tracking_map import model,candidate,render

class Configuration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name)/'Library')
    def tearDown(self):self.tmp.cleanup()
    def create(self,**data):return self.store.create({'date':'2026-10-28',**data})
    def row(self,name='SnBr3',q=2,units='mmol'):return {'name':name,'quantity':q,'unit':units,'lot':'Lote A','notes':'Etapa 1'}
    def test_required_catalog_defaults(self):
        cfg=self.store.configuration();self.assertIn('Cs2CO3',cfg['reagents'])
        self.assertTrue(set(['g','mg','L','mL','µL','mol','mmol']).issubset(cfg['units']))
    def test_custom_reagent_unit_persists_and_deduplicates(self):
        self.create(reagents=[self.row('SnBr3',2,'µmol')]);self.create(reagents=[self.row('snbr3',3,'µmol')])
        cfg=Store(self.store.root).configuration();self.assertEqual(sum(x.lower()=='snbr3' for x in cfg['reagents']),1);self.assertIn('µmol',cfg['units'])
        self.assertEqual(self.store.all()[1]['reagents'][0]['name'],'SnBr3')
    def test_quantities_units_and_glassware_roundtrip(self):
        d=self.create(reagents=[self.row('Cs2CO3',.4114,'g')],glassware='Matraz de tres bocas, 50 mL')
        self.assertAlmostEqual(d['parameters']['Cs2CO3_mg'],411.4);self.assertEqual(d['reagents'][0]['quantity'],.4114);self.assertEqual(d['reagents'][0]['unit'],'g')
        exported=json.loads((self.store.record_dir(d)/'experimento.json').read_text());self.assertEqual(exported['glassware'],d['glassware']);self.assertIn('Cs2CO3',(self.store.record_dir(d)/'REGISTRO.md').read_text())
    def test_no_conversion_between_moles_and_mass(self):
        d=self.create(reagents=[self.row('Cs2CO3',2,'mmol')],parameters={'Cs2CO3_mg':411.4});self.assertNotIn('Cs2CO3_mg',d['parameters']);self.assertEqual(d['reagents'][0]['quantity'],2)
    def test_volume_conversion_and_known_unicode_unit(self):
        d=self.create(reagents=[self.row('OA',400,'μL')]);self.assertEqual(d['parameters']['OA_mL'],.4);self.assertEqual(d['reagents'][0]['unit'],'µL')
    def test_repeated_doses_sum_without_losing_rows(self):
        d=self.create(reagents=[self.row('PbBr2',.1,'g'),self.row('PbBr2',20,'mg')]);self.assertEqual(len(d['reagents']),2);self.assertEqual(d['parameters']['PbBr2_mg'],120)
    def test_unknown_quantity_not_zero(self):
        d=self.create(reagents=[self.row('Cs2CO3',None,'mg')]);self.assertIsNone(d['reagents'][0]['quantity']);self.assertNotIn('Cs2CO3_mg',d['parameters'])
    def test_invalid_quantity_has_no_catalog_side_effect(self):
        before=self.store.configuration()
        for value in (0,-1,True,float('nan'),float('inf'),'no'):
            with self.subTest(value=value),self.assertRaises(ValueError):self.create(reagents=[self.row('SnBr3',value)])
        self.assertEqual(self.store.all(),[]);self.assertEqual(before,self.store.configuration())
    def test_invalid_lineage_has_no_catalog_side_effect(self):
        with self.assertRaises(ValueError):self.create(cs_oleate_batch_id='inexistente',reagents=[self.row()])
        self.assertNotIn('SnBr3',self.store.configuration()['reagents'])
    def test_custom_parameter_is_validated_and_reloaded(self):
        cfg=self.store.configuration();cfg['parameter_definitions'].append({'key':'laser_mW','label':'Potencia del láser','unit':'mW','enabled':True,'signed':False})
        self.store.save_configuration(cfg);self.assertIn('laser_mW',Store(self.store.root).parameter_labels());self.create(parameters={'laser_mW':1.5},parameter_selection=['laser_mW'])
        for value in (-1,True,float('nan')):
            with self.assertRaises(ValueError):self.create(parameters={'laser_mW':value})
    def test_parameter_definitions_cannot_be_removed_or_reinterpreted(self):
        cfg=self.store.configuration();cfg['parameter_definitions']=cfg['parameter_definitions'][1:]
        with self.assertRaises(ValueError):self.store.save_configuration(cfg)
        cfg=self.store.configuration();cfg['parameter_definitions'][0]['unit']='min'
        with self.assertRaises(ValueError):self.store.save_configuration(cfg)
    def test_disable_does_not_erase_records(self):
        d=self.create(parameters={'reaccion_s':5});cfg=self.store.configuration();next(x for x in cfg['parameter_definitions'] if x['key']=='reaccion_s')['enabled']=False
        self.store.save_configuration(cfg);self.assertEqual(self.store.get(d['id'])['parameters']['reaccion_s'],5)
    def test_disallowing_negative_values_does_not_break_historical_data(self):
        self.create(parameters={'temperatura_C':-5});cfg=self.store.configuration();next(d for d in cfg['parameter_definitions'] if d['key']=='temperatura_C')['signed']=False
        with self.assertRaises(ValueError):self.store.save_configuration(cfg)
    def test_stale_configuration_rejected(self):
        old=self.store.configuration();self.store.save_configuration(copy.deepcopy(old))
        with self.assertRaises(ValueError):self.store.save_configuration(old)
    def test_invalid_plot_styles_rollback(self):
        for patch in ({'line_width':0},{'font_size':90},{'colors':['red']},{'legend':'yes'},{'background':'url(bad)'}):
            cfg=self.store.configuration();cfg['plot_styles']['uv'].update(patch)
            with self.assertRaises(ValueError):self.store.save_configuration(cfg)
    def test_plot_and_series_preferences_persist(self):
        cfg=self.store.configuration();cfg['plot_styles']['pl'].update(x_label='λ (nm)',y_label='Emisión',title='Serie A',colors=['#112233'],line_width=3)
        cfg['series_styles']={'r|f|1':{'label':'Serie A','color':'#445566'}};self.store.save_configuration(cfg)
        saved=Store(self.store.root).configuration();self.assertEqual(saved['plot_styles']['pl']['title'],'Serie A');self.assertEqual(saved['series_styles']['r|f|1']['color'],'#445566')
        self.assertEqual(json.loads((self.store.root/'00_Metodos/configuracion.json').read_text())['plot_styles'],saved['plot_styles'])
    def test_template_materials_parameters_glassware_and_revision(self):
        template=self.store.template({'name':'Montaje A','synthesis_type':'nanoparticulas','reagents':[self.row('Cs2CO3',2,'mg')],'parameter_selection':['reaccion_s'],'parameters':{},'conditions':'N2','glassware':'Matraz 50 mL'})
        self.assertEqual(template['glassware'],'Matraz 50 mL');self.assertEqual(template['parameter_selection'],['reaccion_s']);self.assertEqual(template['parameters']['Cs2CO3_mg'],2)
        older=copy.deepcopy(template);template['archived']=True;self.store.template(template)
        with self.assertRaises(ValueError):self.store.template(older)
    def test_legacy_reagents_are_projected_without_modifying_record(self):
        d=self.create(parameters={'PbBr2_mg':233.8,'ODE_mL':15});rows=self.store.records_with_lineage()[0]['material_rows'];self.assertEqual(len(rows),2);self.assertNotIn('reagents',self.store.get(d['id']))
    def test_legacy_reagents_survive_ficha_edit(self):
        d=self.create(parameters={'PbBr2_mg':233.8,'ODE_mL':15});rows=self.store.material_rows(d)
        edited=self.store.update(d['id'],{'parameters':{'reaccion_s':5},'reagents':rows});self.assertEqual(edited['parameters']['PbBr2_mg'],233.8);self.assertEqual(edited['parameters']['ODE_mL'],15)
    def test_cs_consumption_conflict_rejected(self):
        with self.assertRaises(ValueError):self.create(parameters={'volumen_Cs_mL':.4},reagents=[self.row('Cs-oleato',.5,'mL')])

class TrackingMap(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(self.tmp.name)
        self.stock=self.store.create({'date':'2026-10-01','name':'Cs-oleato lote A','synthesis_type':'cs_oleato'})
        self.d=self.store.create({'date':'2026-10-02','name':'Coloide <b>seguro</b>','cs_oleate_batch_id':self.stock['id']})
        self.d=self.store.sample(self.d['id'],{'name':'Película A','kind':'Película','parent':self.d['samples'][0]['id'],'date':'2026-10-03'})
        self.d=self.store.event(self.d['id'],{'kind':'PL temperatura-tiempo','sample':self.d['samples'][-1]['id'],'date':'2026-10-04'})
        self.event=self.d['events'][-1];self.file=self.store.file(self.d['id'],self.event['id'],'PL.csv',content=b'400,1\n401,2\n402,3')
    def tearDown(self):self.tmp.cleanup()
    def test_registered_genealogy(self):
        m=model(self.store.all(),include_files=True);by={x['id']:x for x in m['nodes']};rid='r_'+self.d['id'];sid='s_'+self.d['id']+'_'+self.d['samples'][-1]['id'];eid='e_'+self.d['id']+'_'+self.event['id']
        self.assertEqual(by[rid]['parent'],'r_'+self.stock['id']);self.assertEqual(by[eid]['parent'],sid);self.assertEqual(by['f_'+self.d['id']+'_'+self.file['id']]['parent'],eid)
    def test_single_record_scope_excludes_stock_descendants_and_other_measurements(self):
        child=self.store.create({'date':'2026-10-05','name':'Core shell hija','precursor_links':[{'record_id':self.d['id']}]})
        self.store.event(child['id'],{'kind':'XPS','sample':child['samples'][0]['id'],'date':'2026-10-06'})
        isolated=model(self.store.all(),selected=self.d['id'],scope='record',include_files=True)
        self.assertEqual(isolated['record_count'],1)
        self.assertTrue(all(n['record_id']==self.d['id'] for n in isolated['nodes']))
        self.assertIsNone(next(n for n in isolated['nodes'] if n['kind']=='record')['parent'])
        tree=candidate(isolated,'tree')
        self.assertNotIn('biblioteca',{n['id'] for n in tree['nodes']})
        self.assertEqual(sum(not n.get('parent') for n in tree['nodes']),1)
        for mode in ('tree','timeline'):
            result=render(self.store.all(),selected=self.d['id'],mode=mode,scope='record')
            self.assertEqual(result['model']['record_count'],1)
            self.assertNotIn('Core shell hija',result['html'])
    def test_single_record_scope_requires_selection_and_valid_scope(self):
        with self.assertRaises(ValueError):model(self.store.all(),scope='record')
        with self.assertRaises(ValueError):model(self.store.all(),scope='invalid')
    def test_date_of_file_is_not_inferred_from_upload(self):
        m=model(self.store.all(),include_files=True);f=next(x for x in m['nodes'] if x['kind']=='file');self.assertEqual(f['date'],'')
        spec=candidate(m,'timeline');self.assertNotIn(f['id'],{e['id'] for e in spec['events']});self.assertTrue(all(e['at'].endswith('00:00:00-06:00') for e in spec['events']))
    def test_selected_stock_includes_consumers_and_selected_synthesis_keeps_stock(self):
        for ident in (self.stock['id'],self.d['id']):self.assertEqual(model(self.store.all(),selected=ident)['record_count'],2)
    def test_search_keeps_ancestors(self):self.assertEqual(model(self.store.all(),search='seguro')['record_count'],2)
    def test_unknown_dates_refused_by_timeline_but_retained_in_tree(self):
        d=self.store.create({'category':'archivo','date':'','name':'Archivo sin fecha'});m=model(self.store.all(),selected=d['id']);self.assertEqual(m['undated'],2)
        with self.assertRaises(ValueError):candidate(m,'timeline')
        self.assertEqual(len(candidate(m,'tree')['nodes']),3)
    def test_empty_tree_and_invalid_mode(self):
        m=model(self.store.all(),search='sin coincidencias');self.assertEqual(candidate(m)['nodes'][1]['id'],'empty')
        with self.assertRaises(ValueError):candidate(m,'other')
    def test_cycles_refused(self):
        records=self.store.all();d=next(x for x in records if x['id']==self.d['id']);d['samples'][0]['parent']=d['samples'][1]['id']
        with self.assertRaises(ValueError):model(records)
    def test_real_archify_both_views_local_and_escaped(self):
        for mode in ('tree','timeline'):
            result=render(self.store.all(),mode=mode);self.assertIn('<svg',result['html']);self.assertNotIn('Coloide <b>seguro</b>',result['html']);self.assertIn('seguro',result['html']);self.assertIn("connect-src 'none'",result['html']);self.assertIn('bitacora-map-select',result['html'])

if __name__=='__main__':unittest.main()
