import sqlite3, stat
from pathlib import Path
from fangbridge.memory_merge import apply_real, plan
ROOT=Path(__file__).resolve().parents[1]

def make_db(path, rows):
    c=sqlite3.connect(path)
    c.execute("CREATE TABLE memories(id TEXT,content TEXT,topic_key TEXT,content_hash TEXT)")
    c.executemany("INSERT INTO memories VALUES(?,?,?,?)",rows);c.commit();c.close()

def test_skill_registry_out_of_mypy_ratchet():
    text=(ROOT/'pyproject.toml').read_text()
    assert 'fangbridge.skill_registry' not in text
    assert 'dict[str, Any]' in (ROOT/'src/fangbridge/skill_registry.py').read_text()

def test_memory_apply_real_backup_integrity_atomic(tmp_path):
    source=tmp_path/'source.db';target=tmp_path/'target.db';state=tmp_path/'state'
    make_db(source,[('a','same',None,None),('b','new',None,None),('c','new',None,None)])
    make_db(target,[('x','same',None,None)])
    result=apply_real(source,target,state)
    assert result['real_apply'] is True
    assert result['inserted']==1 and result['after_rows']==2
    assert result['integrity']=='ok' and result['new_by_hash_after']==0
    assert stat.S_IMODE(Path(result['backup']).stat().st_mode)==0o600
    assert stat.S_IMODE(target.stat().st_mode)==0o600
    assert plan(source,target)['new_by_hash']==0

def test_registration_and_closure_docs_explicit_residuals():
    reg=(ROOT/'docs/164-fase-registrazione-operator-provider.md').read_text().lower()
    for name in ('inferway','malibu','ai21','baseten'):
        assert name in reg
    assert 'nessuna carta' in reg and 'secrets.env' in reg and '600' in reg
    closure=(ROOT/'docs/165-chiusura-fase-sviluppo.md').read_text().lower()
    for residual in ('registrazione operator','promozione outcome','maintenance','4 gennaio 2027','dsh'):
        assert residual in closure
