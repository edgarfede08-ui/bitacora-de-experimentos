"""Bitácoras y apariencia independientes de las fichas y los archivos científicos."""
import json
import re
from configuration import clean

DEFAULT_ID = 'mi-bitacora-2026'
DEFAULT = dict(id=DEFAULT_ID, name='Mi Bitácora 2026', _revision=1,
               palette=['#1d5637', '#6ca478', '#36754d', '#acd0a8', '#547b52'],
               background='#f3f8ef', card_style='suave')
STYLES = ('suave', 'recto', 'redondeado')


def ensure(db):
    db.executescript('''CREATE TABLE IF NOT EXISTS journals(id TEXT PRIMARY KEY,data TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS journal_members(record_id TEXT PRIMARY KEY,journal_id TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS journal_preferences(id TEXT PRIMARY KEY,value TEXT NOT NULL);''')
    db.execute('INSERT OR IGNORE INTO journals VALUES (?,?)', (DEFAULT_ID,json.dumps(DEFAULT)))
    db.execute('INSERT OR IGNORE INTO journal_preferences VALUES (?,?)', ('active',DEFAULT_ID))
    from theme import apply_green
    apply_green(db)


def state(store):
    with store.db() as db:
        entries=[json.loads(r[0]) for r in db.execute('SELECT data FROM journals ORDER BY rowid')]
        active=db.execute('SELECT value FROM journal_preferences WHERE id="active"').fetchone()[0]
        members=dict(db.execute('SELECT r.id,COALESCE(m.journal_id,?) FROM records r LEFT JOIN journal_members m ON m.record_id=r.id',(DEFAULT_ID,)))
    return dict(entries=entries, active=active, members=members)


def journal_for(db, record_id):
    row=db.execute('SELECT journal_id FROM journal_members WHERE record_id=?',(record_id,)).fetchone()
    return row[0] if row else DEFAULT_ID


def assign_new(db, record_id):
    active=db.execute('SELECT value FROM journal_preferences WHERE id="active"').fetchone()[0]
    db.execute('INSERT INTO journal_members VALUES (?,?)',(record_id,active))


def color(value):
    if not isinstance(value,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',value):
        raise ValueError('Usa colores hexadecimales, por ejemplo #4665ff.')
    return value.lower()


def save(store, data):
    from core import uid, encode
    action=data.get('action','save')
    with store.lock,store.db() as db:
        db.execute('BEGIN IMMEDIATE')
        if action in ('activate','assign'):
            ident=data.get('id')
            if not db.execute('SELECT 1 FROM journals WHERE id=?',(ident,)).fetchone():raise ValueError('Bitácora inexistente.')
            if action=='activate':db.execute('UPDATE journal_preferences SET value=? WHERE id="active"',(ident,))
            else:
                ids=data.get('records')
                if not isinstance(ids,list) or not ids or len(ids)>5000:raise ValueError('Selecciona los registros que deseas mover.')
                for rid in ids:
                    if not isinstance(rid,str) or not db.execute('SELECT 1 FROM records WHERE id=?',(rid,)).fetchone():raise ValueError('Registro inexistente.')
                    db.execute('INSERT OR REPLACE INTO journal_members VALUES (?,?)',(rid,ident))
            result=dict(id=ident)
        elif action=='save':
            ident=data.get('id') or uid()
            row=db.execute('SELECT data FROM journals WHERE id=?',(ident,)).fetchone()
            old=json.loads(row[0]) if row else None
            if old and data.get('_revision')!=old['_revision']:raise ValueError('La bitácora cambió. Recarga antes de guardar.')
            palette=data.get('palette',DEFAULT['palette'])
            if not isinstance(palette,list) or not 3<=len(palette)<=10:raise ValueError('La paleta necesita entre 3 y 10 colores.')
            style=data.get('card_style','suave')
            if style not in STYLES:raise ValueError('Estilo de tarjeta inválido.')
            item=dict(id=ident,name=clean(data.get('name'),'el nombre de la bitácora',100),
                      palette=[color(c) for c in palette],background=color(data.get('background',DEFAULT['background'])),
                      card_style=style,_revision=(old or {}).get('_revision',0)+1)
            if any(json.loads(r[0])['name'].casefold()==item['name'].casefold() for r in db.execute('SELECT data FROM journals WHERE id<>?',(ident,))):
                raise ValueError('Ya existe una bitácora con ese nombre.')
            db.execute('INSERT OR REPLACE INTO journals VALUES (?,?)',(ident,encode(item)))
            result=item
        else:raise ValueError('Acción de bitácora inválida.')
    return result


def records(store, ident):
    info=state(store)
    if ident not in {j['id'] for j in info['entries']}:raise ValueError('Bitácora inexistente.')
    return [r for r in store.all() if info['members'].get(r['id'])==ident]
