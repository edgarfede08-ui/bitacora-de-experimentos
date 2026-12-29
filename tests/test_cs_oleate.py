"""Trazabilidad y balance de una solución madre compartida entre síntesis."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Store

class CsOleate(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'Library';self.store=Store(self.root)
        self.stock=self.store.create({'date':'2026-10-01','synthesis_type':'cs_oleato'})
    def tearDown(self):self.tmp.cleanup()
    def synthesis(self,volume=None,batch=None,**extra):
        return self.store.create({'date':'2026-10-02','cs_oleate_batch_id':batch or self.stock['id'],'parameters':{} if volume is None else {'volumen_Cs_mL':volume},**extra})
    def summary(self):return self.store.lineage(self.store.get(self.stock['id']))
    def snapshot(self,d):return json.loads((self.store.record_dir(d)/'experimento.json').read_text())
    def test_stock_is_synthesis_with_20_ml_default_and_own_notebook(self):
        self.assertEqual(self.stock['category'],'sintesis');self.assertEqual(self.stock['batch_volume_ml'],20)
        self.assertEqual(self.stock['name'],'Cs-Oleato-01oct26-Lote20mL')
        self.assertEqual(self.stock['samples'][0]['kind'],'Solución madre')
        self.assertTrue((self.store.record_dir(self.stock)/'wolfram/Seguimiento.nb').exists())
    def test_one_batch_many_syntheses_and_exports(self):
        a=self.synthesis(.4);b=self.synthesis(.6);info=self.summary()
        self.assertEqual({x['id'] for x in info['uses']},{a['id'],b['id']})
        self.assertAlmostEqual(info['recorded_used_ml'],1);self.assertAlmostEqual(info['balance_ml'],19)
        self.assertEqual(self.snapshot(a)['cs_oleate']['batch']['id'],self.stock['id'])
        self.assertEqual(len(self.snapshot(self.stock)['cs_oleate']['uses']),2)
        record=(self.store.record_dir(self.stock)/'REGISTRO.md').read_text();self.assertIn(a['id'],record);self.assertIn('19 mL',record)
    def test_missing_volume_not_assumed_zero(self):
        self.synthesis();self.synthesis(.5);info=self.summary()
        self.assertEqual(info['unquantified_uses'],1);self.assertEqual(info['recorded_used_ml'],.5)
        self.assertIsNone(next(x['volume_ml'] for x in info['uses'] if x['volume_ml'] is None))
    def test_existing_synthesis_can_be_linked_without_changing_paths_or_notebooks(self):
        old=self.store.create({'date':'2026-10-03','name':'Histórico'})
        path=self.store.record_dir(old)/'wolfram/Seguimiento.nb';path.write_text('Notebook[{(* manual *)}]')
        updated=self.store.update(old['id'],{'cs_oleate_batch_id':self.stock['id'],'parameters':{'volumen_Cs_mL':.3}})
        self.assertEqual(updated['folder'],old['folder']);self.assertEqual(path.read_text(),'Notebook[{(* manual *)}]')
        self.assertEqual(len(self.summary()['uses']),1)
    def test_unlinked_history_stays_unlinked(self):
        d=self.store.create({'date':'2026-10-01','name':'Sin información','parameters':{'volumen_Cs_mL':.4}})
        self.assertIsNone(self.store.lineage(d)['batch']);self.assertEqual(self.summary()['uses'],[])
    def test_invalid_batch_volume(self):
        for value in (0,-1,True,float('nan'),float('inf'),'texto',None):
            with self.subTest(value=value),self.assertRaises(ValueError):self.store.create({'date':'2026-10-01','synthesis_type':'cs_oleato','batch_volume_ml':value})
        self.assertEqual(len(self.store.all()),1)
    def test_invalid_consumed_volume(self):
        for value in (0,-1,True,float('nan'),float('inf'),'texto'):
            with self.subTest(value=value),self.assertRaises(ValueError):self.synthesis(value)
        self.assertEqual(self.summary()['uses'],[])
    def test_wrong_or_missing_lot(self):
        ordinary=self.store.create({'date':'2026-10-01'})
        for lot in ('inventado',ordinary['id'],123):
            with self.subTest(lot=lot),self.assertRaises(ValueError):self.synthesis(.4,batch=lot)
    def test_stock_cannot_consume_or_link_to_itself(self):
        with self.assertRaises(ValueError):self.store.update(self.stock['id'],{'cs_oleate_batch_id':self.stock['id']})
        with self.assertRaises(ValueError):self.store.update(self.stock['id'],{'parameters':{'volumen_Cs_mL':.5}})
    def test_reference_cannot_be_stock_or_consumer(self):
        for extra in ({'synthesis_type':'cs_oleato'},{'cs_oleate_batch_id':self.stock['id']}):
            with self.assertRaises(ValueError):self.store.create({'name':'Referencia','date':'','category':'referencia',**extra})
    def test_dates_in_both_directions(self):
        with self.assertRaises(ValueError):self.synthesis(.4,date='2026-09-30')
        d=self.synthesis(.4)
        with self.assertRaises(ValueError):self.store.update(self.stock['id'],{'date':'2026-10-03'})
        with self.assertRaises(ValueError):self.store.update(d['id'],{'date':'2026-09-30'})
        self.assertEqual(self.store.get(self.stock['id'])['date'],'2026-10-01')
    def test_overdraw_and_stock_resize_rollback(self):
        d=self.synthesis(12)
        with self.assertRaises(ValueError):self.synthesis(9)
        with self.assertRaises(ValueError):self.store.update(d['id'],{'parameters':{'volumen_Cs_mL':21}})
        with self.assertRaises(ValueError):self.store.update(self.stock['id'],{'batch_volume_ml':11})
        self.assertEqual(self.summary()['recorded_used_ml'],12)
        self.store.update(self.stock['id'],{'batch_volume_ml':30});self.assertEqual(self.summary()['balance_ml'],18)
    def test_balance_tolerance_scales_with_volume(self):
        tiny=self.store.create({'date':'2026-10-01','synthesis_type':'cs_oleato','batch_volume_ml':1e-12})
        self.synthesis(1e-12,batch=tiny['id'])
        with self.assertRaises(ValueError):self.synthesis(1e-12,batch=tiny['id'])
        decimal=self.store.create({'date':'2026-10-01','synthesis_type':'cs_oleato','batch_volume_ml':.3})
        self.synthesis(.1,batch=decimal['id']);self.synthesis(.2,batch=decimal['id'])
        self.assertEqual(self.store.lineage(decimal)['balance_ml'],0)
        huge=self.store.create({'date':'2026-10-01','synthesis_type':'cs_oleato','batch_volume_ml':1e308})
        self.synthesis(1e308,batch=huge['id'])
        with self.assertRaises(ValueError):self.synthesis(1e308,batch=huge['id'])
    def test_relink_and_unlink_refresh_both_lots(self):
        d=self.synthesis(1);other=self.store.create({'date':'2026-10-01','synthesis_type':'cs_oleato','name':'Otro'})
        self.store.update(d['id'],{'cs_oleate_batch_id':other['id']})
        self.assertEqual(self.snapshot(self.stock)['cs_oleate']['uses'],[])
        self.assertEqual(len(self.snapshot(other)['cs_oleate']['uses']),1)
        self.store.update(d['id'],{'cs_oleate_batch_id':''});self.assertEqual(self.snapshot(other)['cs_oleate']['uses'],[])
    def test_stock_rename_refreshes_consumer_export(self):
        d=self.synthesis(.4);self.store.update(self.stock['id'],{'name':'Lote corregido'})
        self.assertEqual(self.snapshot(d)['cs_oleate']['batch']['name'],'Lote corregido')
    def test_stock_with_consumers_cannot_be_retyped(self):
        self.synthesis(.4)
        with self.assertRaises(ValueError):self.store.update(self.stock['id'],{'synthesis_type':'nanoparticulas'})
    def test_characterized_record_cannot_change_type(self):
        d=self.store.create({'date':'2026-10-01'});self.store.event(d['id'],{'kind':'TEM','sample':d['samples'][0]['id'],'date':'2026-10-02'})
        with self.assertRaises(ValueError):self.store.update(d['id'],{'synthesis_type':'cs_oleato','batch_volume_ml':20})
    def test_parallel_consumers_cannot_overdraw(self):
        other=Store(self.root)
        def attempt(store):
            try:return store.create({'date':'2026-10-02','cs_oleate_batch_id':self.stock['id'],'parameters':{'volumen_Cs_mL':12}})
            except ValueError:return None
        with ThreadPoolExecutor(2) as pool:results=list(pool.map(attempt,[self.store,other]))
        self.assertEqual(sum(x is not None for x in results),1);self.assertEqual(self.summary()['recorded_used_ml'],12)
    def test_seed_template_is_idempotent_for_existing_library(self):
        Store(self.root);Store(self.root)
        stock_templates=[t for t in self.store.templates() if t.get('id')=='base-cs-oleato']
        self.assertEqual(len(stock_templates),1);self.assertEqual(stock_templates[0]['batch_volume_ml'],20)
    def test_templates_validate_volume_and_do_not_copy_lot_identity(self):
        with self.assertRaises(ValueError):self.store.template({'name':'Incorrecto','synthesis_type':'cs_oleato','batch_volume_ml':-20})
        template=self.store.template({'name':'Base','cs_oleate_batch_id':self.stock['id'],'parameters':{'volumen_Cs_mL':.4}})
        self.assertNotIn('cs_oleate_batch_id',template)
    def test_wolfram_loader_exposes_lineage_without_overwriting_manual_code(self):
        p=self.store.record_dir(self.stock)/'wolfram';(p/'analisis.wl').write_text('(* mi análisis *)')
        self.store.update(self.stock['id'],{'notes':'Nota'})
        self.assertIn('csOleato = Lookup[experimento, "cs_oleate", Null]',(p/'inicio.wl').read_text())
        self.assertEqual((p/'analisis.wl').read_text(),'(* mi análisis *)')

if __name__=='__main__':unittest.main()
