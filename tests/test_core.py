import unittest
import tempfile
import json
import sqlite3
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Store, sha
from spectra import read_series, integrate, regression, quantum_yield, number

class Workflow(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name)/'Biblioteca')
        self.d=self.store.create({'date':'2026-10-16','compound':'CsPbBr3','main_parameter':'5s-QuenchingRapido','parameters':{'inyeccion_s':5},'notes':'Prueba con ñ, μ y saltos\nsegunda línea'})
    def tearDown(self):self.tmp.cleanup()
    def test_name_and_export(self):
        self.assertEqual(self.d['name'],'CsPbBr3-16oct26-5s-QuenchingRapido')
        p=self.store.root/self.d['folder'];self.assertEqual(json.loads((p/'experimento.json').read_text())['id'],self.d['id']);self.assertTrue((p/'wolfram/Seguimiento.nb').exists())
    def test_duplicate_name_is_distinct(self):
        second=self.store.create({'date':'2026-10-16','name':self.d['name']});self.assertNotEqual(self.d['folder'],second['folder'])
    def test_user_analysis_preserved(self):
        p=self.store.root/self.d['folder']/'wolfram/analisis.wl';p.write_text('(* análisis manual *)');self.store.update(self.d['id'],{'notes':'nuevo'});self.assertEqual(p.read_text(),'(* análisis manual *)')
    def test_notebook_preserved(self):
        p=self.store.root/self.d['folder']/'wolfram/Seguimiento.nb';p.write_text('Notebook[{}]');self.store.update(self.d['id'],{'notes':'nuevo'});self.assertEqual(p.read_text(),'Notebook[{}]')
    def test_rename_keeps_paths(self):
        d=self.store.update(self.d['id'],{'name':'Nombre corregido'});self.assertEqual(d['folder'],self.d['folder'])
    def test_genealogy(self):
        d=self.store.sample(self.d['id'],{'name':'Película P01','kind':'Película delgada','parent':self.d['samples'][0]['id'],'date':'2026-10-18'})
        s=d['samples'][-1];self.assertEqual(s['parent'],self.d['samples'][0]['id'])
        d=self.store.event(d['id'],{'kind':'PL temperatura-tiempo','sample':s['id'],'date':'2026-10-19','temperature':'80','elapsed':'30 min'})
        self.assertEqual(d['events'][-1]['sample'],s['id'])
    def test_event_before_sample_rejected(self):
        with self.assertRaises(ValueError):self.store.event(self.d['id'],{'kind':'TEM','sample':self.d['samples'][0]['id'],'date':'2026-10-15'})
    def test_sample_before_parent_rejected(self):
        with self.assertRaises(ValueError):self.store.sample(self.d['id'],{'name':'P01','parent':self.d['samples'][0]['id'],'date':'2026-10-15'})
    def test_parent_must_exist(self):
        with self.assertRaises(ValueError):self.store.sample(self.d['id'],{'name':'P01','parent':'inventado','date':'2026-10-18'})
    def test_attachments_never_overwritten(self):
        d=self.store.event(self.d['id'],{'kind':'UV-Vis','sample':self.d['samples'][0]['id'],'date':'2026-10-16'});e=d['events'][-1]['id']
        a=self.store.file(d['id'],e,'test.csv',content=b'1,2\n2,3\n3,4');b=self.store.file(d['id'],e,'test.csv',content=b'other')
        self.assertNotEqual(a['path'],b['path']);self.assertEqual(sha(self.store.filepath(d['id'],a['id'])),a['sha256']);self.assertNotEqual(a['sha256'],b['sha256'])
    def test_invalid_parameters(self):
        with self.assertRaises(ValueError):self.store.update(self.d['id'],{'parameters':{'PbBr2_mg':-1}})
        with self.assertRaises(ValueError):self.store.update(self.d['id'],{'parameters':{'ODE_mL':float('nan')}})
        self.assertEqual(self.store.get(self.d['id'])['parameters'],{'inyeccion_s':5})
    def test_audit_and_backup(self):
        self.store.update(self.d['id'],{'notes':'editada'});self.assertEqual(self.store.history(self.d['id'])[0]['action'],'editar ficha');p=self.store.backup()
        with sqlite3.connect(p) as db:self.assertEqual(db.execute('SELECT count(*) FROM records').fetchone()[0],1)
    def test_correct_date(self):
        d=self.store.update(self.d['id'],{'date':'2026-10-14'});self.assertEqual(d['samples'][0]['date'],'2026-10-14');self.assertEqual(d['folder'],self.d['folder'])
    def test_reference_unknown_date(self):
        d=self.store.create({'name':'RB histórico','category':'referencia','date':''});self.assertEqual(d['date'],'')
    def test_template_snapshot(self):
        self.store.template({'name':'mi montaje','parameters':{'inyeccion_s':5},'resources':'Aguja 20G'});self.assertTrue(any(t['name']=='mi montaje' for t in self.store.templates()))

class Spectra(unittest.TestCase):
    def temp(self,text,suffix):
        p=Path(tempfile.mktemp(suffix=suffix));p.write_text(text);self.addCleanup(p.unlink);return p
    def test_multicolumn_scientific(self):
        p=self.temp('Hex,,D1,,\nWavelength,Abs,Wavelength,Abs,\n800,-1.2E-6,800,0.1,\n799,0,799,0.2,\n798,1,798,0.3,\n','.csv');s=read_series(p);self.assertEqual(len(s),2);self.assertEqual(s[1]['column'],3);self.assertEqual(s[1]['label'],'D1');self.assertEqual(s[0]['points'][0][0],798)
    def test_ssm_and_jasco(self):
        for header in ['" File: arbitrary\n" SCOPE Time:25ms\n','TITLE\tsample\nNPOINTS\t3\nXYDATA\n']:
            p=self.temp(header+'400\t1.2E+002\n401\t125\n402\t130\n','.txt');self.assertEqual(read_series(p)[0]['points'][0],[400,120])
    def test_numeric_injection_rejected(self):
        for s in ('nan','Infinity','1+1','__import__("os")','2;Quit[]'):
            with self.assertRaises(ValueError):number(s)
    def test_nonuniform_integration_and_endpoints(self):self.assertAlmostEqual(integrate([[3,3],[0,0],[1,1]],.5,2.5),3)
    def test_baseline(self):self.assertAlmostEqual(integrate([[0,3],[1,3],[3,3]],.5,2.5,1),4)
    def test_no_extrapolation(self):
        with self.assertRaises(ValueError):integrate([[1,1],[2,2]],0,3)
    def test_duplicate_rejected(self):
        p=self.temp('1,2\n1,3\n2,4\n','.csv')
        with self.assertRaises(ValueError):read_series(p)
    def test_fit_free_intercept(self):
        r=regression([[.01,3],[.02,5],[.03,7]]);self.assertAlmostEqual(r['slope'],200);self.assertAlmostEqual(r['intercept'],1);self.assertAlmostEqual(r['r2'],1)
    def test_qy_refractive_index(self):
        r=quantum_yield([[.01,2],[.02,4],[.03,6]],[[.01,4],[.02,8],[.03,12]],.49,1.375,1.36);self.assertAlmostEqual(r['phi'],.49*.5*(1.375/1.36)**2)
    def test_invalid_dilutions(self):
        for p in ([[.2,3],[.3,4],[.4,5]],[[.01,1],[.01,2],[.01,3]],[[.01,3],[.02,2],[.03,1]],[[.01,1],[.02,2]]):
            with self.assertRaises(ValueError):regression(p)
    def test_above_one_warns_not_clipped(self):
        r=quantum_yield([[.01,4],[.02,8],[.03,12]],[[.01,2],[.02,4],[.03,6]],.9,1,1);self.assertAlmostEqual(r['phi'],1.8);self.assertTrue(r['warnings'])

if __name__=='__main__':unittest.main()
