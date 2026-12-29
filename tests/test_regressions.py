import base64
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Store,sha
from desktop import DesktopBridge
from runtime import LibraryLease
from spectra import read_series,integrate,interpolate,regression

class Regressions(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.store=Store(self.root/'Library')
        self.d=self.store.create({'name':'Ensayo','date':'2026-10-26'});self.id=self.d['id']
        self.d=self.store.event(self.id,{'date':'2026-10-26','kind':'UV-Vis','sample':self.d['samples'][0]['id']});self.event=self.d['events'][0]['id']
    def tearDown(self):self.tmp.cleanup()
    def source(self,name='source.csv',content='400,1\n401,2\n402,3\n'):
        p=self.root/name;p.write_text(content);return p
    def test_one_writer_per_library(self):
        with LibraryLease(self.store.root):
            with self.assertRaises(ValueError):LibraryLease(self.store.root).acquire()
        with LibraryLease(self.store.root):pass
    def test_stale_revision_rejected(self):
        old=self.store.get(self.id);self.store.update(self.id,{'notes':'nueva'})
        with self.assertRaises(ValueError):self.store.update(self.id,{'notes':'vieja','_revision':old['_revision']})
        self.assertEqual(self.store.get(self.id)['notes'],'nueva')
    def test_store_revision_conflict(self):
        other=Store(self.store.root);old=other.get(self.id);self.store.update(self.id,{'notes':'nueva'})
        with self.assertRaises(ValueError):other._save(old,'sobrescritura')
    def test_export_failure_does_not_undo_saved_record(self):
        with patch.object(self.store,'export',side_effect=OSError('disco de exportación lleno')):
            result=self.store.update(self.id,{'notes':'guardada'})
        self.assertEqual(result['notes'],'guardada');self.assertEqual(self.store.get(self.id)['notes'],'guardada');self.assertTrue(self.store.export_errors)
        self.assertEqual(self.store.repair_exports(),[])
    def test_batch_missing_source_has_no_partial_import(self):
        good=self.source()
        with self.assertRaises(ValueError):self.store.add_files(self.id,self.event,[{'name':'a.csv','source':good},{'name':'missing','source':self.root/'missing'}])
        self.assertEqual(self.store.get(self.id)['files'],[])
    def test_batch_copy_failure_cleans_orphans(self):
        good=self.source()
        with patch('core.shutil.copy2',side_effect=OSError('sin espacio')):
            with self.assertRaises(OSError):self.store.file(self.id,self.event,'a.csv',source=good)
        self.assertEqual(self.store.get(self.id)['files'],[])
        self.assertEqual(list(self.store.record_dir(self.d).glob('datos/*/*')),[])
    def test_external_change_detected(self):
        f=self.store.file(self.id,self.event,'a.csv',source=self.source());p=self.store.filepath(self.id,f['id']);p.write_text('modified')
        with self.assertRaises(ValueError):self.store.filepath(self.id,f['id'])
    def test_escaped_folder_and_symlink_rejected(self):
        d=dict(self.d);d['folder']='../outside'
        with self.assertRaises(ValueError):self.store.record_dir(d)
        (self.store.record_dir(self.d)/'link').symlink_to(self.root,target_is_directory=True)
        with self.assertRaises(ValueError):self.store.safe_path(self.d,'link/secret')
    def test_template_numeric_validation(self):
        with self.assertRaises(ValueError):self.store.template({'name':'bad','parameters':{'rpm_1':-1}})
    def test_temperature_validation(self):
        with self.assertRaises(ValueError):self.store.event(self.id,{'kind':'PL coloide','date':'2026-10-26','sample':self.d['samples'][0]['id'],'temperature':'NaN'})
    def test_desktop_import_requires_picker_grant(self):
        service=SimpleNamespace(store=self.store);window=SimpleNamespace(create_file_dialog=lambda *a,**kw:[str(self.source())]);webview=SimpleNamespace(FileDialog=SimpleNamespace(OPEN=1,SAVE=2))
        bridge=DesktopBridge(service,window,webview)
        with self.assertRaises(ValueError):bridge.import_selected(self.id,self.event,'inventado')
        chosen=bridge.choose_files();result=bridge.import_selected(self.id,self.event,chosen['grant']);self.assertEqual(len(result),1)
        with self.assertRaises(ValueError):bridge.import_selected(self.id,self.event,chosen['grant'])
    def test_desktop_export_and_cancel(self):
        output=self.root/'output.json';window=SimpleNamespace(create_file_dialog=lambda *a,**kw:[str(output)]);bridge=DesktopBridge(SimpleNamespace(store=self.store),window,SimpleNamespace(FileDialog=SimpleNamespace(SAVE=1)))
        self.assertEqual(bridge.save_bytes('output.json',base64.b64encode(b'{"ok":true}').decode())['path'],str(output));self.assertEqual(output.read_bytes(),b'{"ok":true}')
        window.create_file_dialog=lambda *a,**kw:None;self.assertTrue(bridge.save_bytes('x.json','e30=')['cancelled'])
    def test_export_never_silently_overwrites(self):
        output=self.root/'existing.json';output.write_text('original')
        window=SimpleNamespace(create_file_dialog=lambda *a,**kw:[str(output)],create_confirmation_dialog=lambda *a:False)
        bridge=DesktopBridge(SimpleNamespace(store=self.store),window,SimpleNamespace(FileDialog=SimpleNamespace(SAVE=1)))
        self.assertTrue(bridge.save_bytes('existing.json','e30=')['cancelled']);self.assertEqual(output.read_text(),'original')
    def test_desktop_export_protects_library(self):
        window=SimpleNamespace(create_file_dialog=lambda *a,**kw:[str(self.store.dbpath)]);bridge=DesktopBridge(SimpleNamespace(store=self.store),window,SimpleNamespace(FileDialog=SimpleNamespace(SAVE=1)))
        with self.assertRaises(ValueError):bridge.save_bytes('output.json','e30=')
    def test_parser_rejects_truncated_signal(self):
        p=self.source(content='400,1\n401,2\n402,BAD\n403,4\n404,5\n405,6\n')
        with self.assertRaises(ValueError):read_series(p)
    def test_parser_rejects_multiple_acquisitions(self):
        p=self.source(content='400,1\n401,2\n402,3\nSecond acquisition\n500,4\n501,5\n502,6\n')
        with self.assertRaises(ValueError):read_series(p)
    def test_utf16_and_decimal_comma(self):
        p=self.root/'europe.csv';p.write_text('Lambda;Abs\n400;0,01\n401;0,02\n402;0,03\n',encoding='utf-16')
        self.assertEqual(read_series(p)[0]['points'][1],[401,.02])
    def test_integral_finite_and_unique(self):
        for points in ([],[[0,1],[0,2]],[[0,1],[1,float('nan')]]):
            with self.assertRaises(ValueError):integrate(points,0,1)
        with self.assertRaises(ValueError):integrate([[0,1],[1,2]],0,1,float('nan'))
    def test_interpolation_sorts(self):self.assertAlmostEqual(interpolate([[3,3],[1,1]],2),2)
    def test_regression_invalid_structure(self):
        for pairs in ([[.01,1,2],[.02,2,3],[.03,4,5]],[[.01,1],[.02,float('inf')],[.03,4]]):
            with self.assertRaises(ValueError):regression(pairs)

if __name__=='__main__':unittest.main()
