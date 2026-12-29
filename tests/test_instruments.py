import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Store
from extension_service import equipment
from instruments import normalize
from genealogy import event_parents
import registration


class Instruments(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name)/'Biblioteca')
        self.d = self.store.create(dict(name='CsPbBr3', date='2026-07-23'))
        self.catalog = equipment(self.store)

    def tearDown(self):
        self.tmp.cleanup()

    def test_seed_once_and_custom_equipment_keeps_techniques(self):
        self.assertEqual(len(self.catalog), 8)
        self.assertEqual(equipment(self.store), self.catalog)
        eq = equipment(self.store, dict(name='Mi láser', techniques=['PL']))
        self.assertEqual(equipment(self.store, dict(name='Mi láser',profile='Pares'))['techniques'], ['PL'])
        self.assertEqual(eq['id'], equipment(self.store)[-1]['id'])

    def test_multiple_devices_and_optional_laser(self):
        ids = [self.catalog[0]['id'],self.catalog[2]['id']]
        e = dict(kind='PLQY',equipment_ids=ids,laser_source='405 nm',laser_power='2.5',laser_power_unit='mW',laser_pulses='Continuo')
        normalize(self.store,e)
        self.assertEqual(len(e['equipment']),2)
        self.assertIn('Cary 5000',e['instrument'])
        self.assertEqual(e['laser_power'],2.5)

    def test_reject_incompatible_missing_and_duplicate_devices(self):
        for ids in [[self.catalog[0]['id']],['desconocido'],[self.catalog[2]['id']]*2]:
            with self.assertRaises(ValueError):normalize(self.store,dict(kind='PL',equipment_ids=ids))

    def test_invalid_power_and_missing_units(self):
        for power in [0,-1,'nan',True]:
            with self.assertRaises(ValueError):normalize(self.store,dict(laser_power=power,laser_power_unit='mW'))
        with self.assertRaises(ValueError):normalize(self.store,dict(laser_power=1))

    def test_chronological_repeat_preserves_sources_and_devices(self):
        rid=self.d['id'];sid=self.d['samples'][0]['id']
        a=self.store.event(rid,dict(kind='UV-Vis',date='2026-07-24',sample=sid,equipment_ids=[self.catalog[0]['id']]))
        b=self.store.event(rid,dict(kind='UV-Vis',date='2026-08-01',sample=sid,equipment_ids=[self.catalog[1]['id']],tracking_mode='time_series'))
        self.assertEqual(len(b['samples']),1)
        self.assertEqual(event_parents(b)[b['events'][-1]['id']],a['events'][0]['id'])
        self.assertNotEqual(b['events'][0]['equipment_ids'],b['events'][1]['equipment_ids'])

    def test_registration_keeps_equipment_and_laser_in_template(self):
        draft=registration.normalize_draft(self.store,dict(kind='PL',equipment_ids=[self.catalog[2]['id']],tracking_mode='time_series',laser_source='Pulsado',laser_pulses='100 fs',laser_power=3,laser_power_unit='mW'))
        self.assertEqual(draft['laser_pulses'],'100 fs')
        self.assertEqual(draft['equipment_ids'],[self.catalog[2]['id']])
        self.assertIn('SILVER',draft['instrument'])


if __name__=='__main__':unittest.main()
