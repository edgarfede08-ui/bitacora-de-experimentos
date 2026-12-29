"""La tabla amplía las fichas sin convertir datos reportados en mediciones validadas."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Store,sha
from importar_tabla import apply_table,load_rows,import_table,DEFAULT_SPEC
SOURCE=DEFAULT_SPEC.with_suffix('.tsv')

class TableImport(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'Library';self.store=Store(self.root);self.originals={}
        for key,dt,name in [('12ago','2026-08-12','CsPbBr3-12ago26'),('20ago','2026-08-20','CsPbBr3-20ago26-QuenchingR-5.5s'),('24ago','2026-08-24','CsPbBr3-24ago26-QuenchingR-585ms'),('28ago','2026-08-28','CsPbBr3-28ago26-420ms'),('TMS','2026-07-23','CsPbBr3-TMS-23jul26 (por confirmar)')]:
            d=self.store.create({'date':dt,'name':name,'compound':'CsPbBr3','legacy_key':key,'notes':'Nota existente'})
            d=self.store.event(d['id'],{'kind':'Archivo histórico','legacy':True,'date':'','sample':d['samples'][0]['id'],'notes':'Origen sin fecha'})
            self.store.file(d['id'],d['events'][0]['id'],'datos.txt',content=b'original')
            self.originals[key]=self.store.get(d['id'])
        self.stock=self.store.create({'name':'Cs-Ol-26oct26','date':'2026-10-26','synthesis_type':'cs_oleato','parameters':{'ODE_mL':16,'OA_mL':4},'notes':'Lote personal: conservar.'})
    def tearDown(self):self.tmp.cleanup()
    def by_date(self,date):return next(d for d in self.store.all() if d['date']==date)
    def test_counts_and_idempotence(self):
        report=apply_table(self.store,SOURCE);self.assertEqual(report['counts'],{'created':21,'updated':5,'unchanged':0,'skipped':4})
        records=self.store.all();second=apply_table(self.store,SOURCE)
        self.assertEqual(second['counts'],{'created':0,'updated':0,'unchanged':26,'skipped':4});self.assertEqual(records,self.store.all())
    def test_confirmed_times_and_aliases(self):
        apply_table(self.store,SOURCE)
        a=self.by_date('2026-08-24');b=self.by_date('2026-08-28')
        self.assertEqual(a['parameters']['reaccion_s'],5.85);self.assertEqual(b['parameters']['reaccion_s'],4.2)
        self.assertNotIn('inyeccion_s',a['parameters']);self.assertIn('585ms',' '.join(a['aliases']))
        self.assertIn('aproximado',b['review']);self.assertEqual(self.by_date('2026-08-12')['parameters']['quenching_s'],6.85)
    def test_explicit_stock_links_only(self):
        apply_table(self.store,SOURCE)
        octlot=self.by_date('2025-10-10');jullot=self.by_date('2026-07-03')
        self.assertEqual(len(self.store.lineage(octlot)['uses']),4);self.assertEqual(len(self.store.lineage(jullot)['uses']),3)
        self.assertEqual(self.store.lineage(octlot)['unquantified_uses'],4)
        self.assertEqual(octlot['parameters']['Cs2CO3_mg'],411.4)
        self.assertEqual(jullot['parameters']['Cs2CO3_mg'],412)
        self.assertIsNone(self.store.lineage(self.by_date('2026-06-11'))['batch'])
        self.assertEqual(self.store.get(self.stock['id']),self.stock)
    def test_ambiguous_values_not_chosen_or_corrected(self):
        apply_table(self.store,SOURCE)
        d=self.by_date('2026-06-24');self.assertNotIn('temperatura_C',d['parameters']);self.assertNotIn('reaccion_s',d['parameters'])
        self.assertIn('180 °C',d['conditions']);self.assertIn('160 °C',d['conditions'])
        self.assertEqual(self.by_date('2026-07-15')['reported_characterizations']['emission'],'415')
        self.assertIn('030426',self.by_date('2026-07-03')['aliases'][0])
    def test_reported_qy_is_not_an_analysis_or_a_dated_measurement(self):
        apply_table(self.store,SOURCE);d=self.by_date('2026-08-12');r=d['reported_characterizations']
        self.assertEqual(r['plqy_percent'],64);self.assertFalse(r['source_flags']['PLQY']);self.assertEqual(r['measurement_date'],'')
        self.assertEqual(d['events'],self.originals['12ago']['events']);self.assertNotIn('analyses',d['events'][0])
        self.assertEqual(self.by_date('2026-08-24')['reported_characterizations']['plqy_percent'],66.5)
    def test_preserves_all_existing_material(self):
        old=self.originals['24ago'];p=self.store.record_dir(old)/'wolfram';(p/'analisis.wl').write_text('(* Manual *)');(p/'Seguimiento.nb').write_text('Notebook[{(* Manual *)}]')
        apply_table(self.store,SOURCE)
        for original in self.originals.values():
            current=self.store.get(original['id']);self.assertEqual(current['folder'],original['folder']);self.assertEqual(current['events'],original['events']);self.assertEqual(current['files'],original['files']);self.assertEqual(current['samples'],original['samples']);self.assertIn('Nota existente',current['notes'])
        self.assertEqual((p/'analisis.wl').read_text(),'(* Manual *)');self.assertEqual((p/'Seguimiento.nb').read_text(),'Notebook[{(* Manual *)}]')
    def test_preparations_and_aliquots_are_typed(self):
        apply_table(self.store,SOURCE)
        for day in ('2025-11-10','2026-06-17'):
            d=self.by_date(day);self.assertEqual(d['synthesis_type'],'preparacion');self.assertEqual(d['samples'][0]['kind'],'Reactivo / material');self.assertIsNone(self.store.lineage(d))
        d=self.by_date('2026-06-16');self.assertEqual([s['reaction_elapsed_s'] for s in d['samples'][1:]],[10,20,30,40,60]);self.assertNotIn('reaccion_s',d['parameters'])
    def test_provenance_and_exports(self):
        apply_table(self.store,SOURCE);d=self.by_date('2026-08-24');p=self.store.record_dir(d)
        source=d['source_entries'][0];self.assertEqual(source['row'],29);self.assertEqual(source['raw']['Label'],'CsPbBr3-24ago26-QuenchingR-585ms');self.assertEqual(source['source_sha256'],sha(SOURCE))
        self.assertEqual(json.loads((p/'experimento.json').read_text())['reported_characterizations']['plqy_percent'],66.5)
        self.assertIn('66.5',(p/'REGISTRO.md').read_text());self.assertIn('datosReportados = Lookup',(p/'wolfram/inicio.wl').read_text())
    def test_conflicting_manual_parameter_is_preserved(self):
        d=self.originals['24ago'];self.store.update(d['id'],{'parameters':{'reaccion_s':6}})
        apply_table(self.store,SOURCE);d=self.store.get(d['id']);self.assertEqual(d['parameters']['reaccion_s'],6);self.assertIn('Conflicto en reaccion_s',d['review'])
    def test_desktop_javascript_unicode_is_not_truncated(self):
        from desktop_js import evaluate_js
        class Window:
            def evaluate_js(self,script):
                self.script=script
                return 'ok'
        window=Window();original='toast("Preparación, emisión, °C, μL y jeringas")'
        self.assertEqual(evaluate_js(window,original),'ok')
        self.assertTrue(window.script.isascii());self.assertEqual(json.loads(window.script[5:-1]),original)
    def test_source_not_matching_review_is_rejected(self):
        path=Path(self.tmp.name)/'changed.tsv';path.write_bytes(SOURCE.read_bytes()+b'\n')
        with self.assertRaises(ValueError):load_rows(path)
    def test_cli_preflight_backup_and_source_copy(self):
        report=import_table(self.root,SOURCE);self.assertTrue(Path(report['backup']).exists());self.assertEqual(sha(self.root/report['source']),sha(SOURCE));self.assertEqual(report['export_errors'],[])
        self.assertTrue((self.root/'00_Fuentes'/('IMPORTACION-'+sha(SOURCE)[:12]+'.md')).exists())

if __name__=='__main__':unittest.main()
