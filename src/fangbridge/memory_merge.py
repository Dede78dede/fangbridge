"""Fase93/163 merge memoria additive: plan/apply-copy/apply-real, mai purge.

apply_copy non modifica i reali. apply_real richiede conferma esplicita
operator, crea backup SQLite 600 e copia di lavoro 600, inserisce solo hash
nuovi, verifica integrity/conteggi e sostituisce il target atomicamente.
Nessun DELETE fisico; rollback = ripristino del backup nominato.
"""
from __future__ import annotations
import hashlib, os, shutil, sqlite3, time
from pathlib import Path
from typing import Any
def _hash(s:str)->str:return hashlib.sha256((s or "").encode()).hexdigest()
def _rows(path:Path) -> tuple[list[str], list[dict[str, Any]]]:
    c=sqlite3.connect(f"file:{path}?mode=ro",uri=True)
    try:
        cols=[r[1] for r in c.execute("PRAGMA table_info(memories)")]
        rows=c.execute("SELECT * FROM memories").fetchall()
        return cols,[dict(zip(cols,r)) for r in rows]
    finally:c.close()
def plan(source:Path|str,target:Path|str)->dict[str,Any]:
    source,target=Path(source),Path(target)
    _,srows=_rows(source);_,trows=_rows(target)
    th={_hash(str(r.get("content") or "")) for r in trows}
    topics={str(r.get("topic_key")) for r in trows if r.get("topic_key")}
    new=[r for r in srows if _hash(str(r.get("content") or "")) not in th]
    conflicts=[r for r in new if r.get("topic_key") and str(r["topic_key"]) in topics]
    return {"schema":"fangbridge.memory-merge-plan/1","source":str(source),"target":str(target),
      "source_rows":len(srows),"target_rows":len(trows),"new_by_hash":len(new),
      "duplicate_hash":len(srows)-len(new),"topic_conflicts":len(conflicts),
      "physical_delete":False,"real_apply":False,
      "gate":"backup600+integrity+conteggi+rollback+conferma operator per apply reale"}
def apply_copy(source:Path|str,target:Path|str,out:Path|str)->dict[str,Any]:
    source,target,out=Path(source),Path(target),Path(out)
    if out.resolve() in (source.resolve(),target.resolve()):raise ValueError("out deve essere copia separata")
    out.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    backup=out.with_suffix(out.suffix+f".backup-{time.strftime('%Y%m%d-%H%M%S')}")
    shutil.copy2(target,backup);os.chmod(backup,0o600)
    shutil.copy2(target,out);os.chmod(out,0o600)
    before=plan(source,out)
    scols,srows=_rows(source)
    conn=sqlite3.connect(out)
    try:
        tcols=[r[1] for r in conn.execute("PRAGMA table_info(memories)")]
        # additive schema columns if target old
        for col,typ in [("content_hash","TEXT"),("topic_key","TEXT"),("deleted_reason","TEXT"),
                        ("deleted_at","REAL"),("archived_at","REAL")]:
            if col not in tcols:conn.execute(f"ALTER TABLE memories ADD COLUMN {col} {typ}")
        tcols=[r[1] for r in conn.execute("PRAGMA table_info(memories)")]
        existing={_hash(str(r[0] or "")) for r in conn.execute("SELECT content FROM memories")}
        ids={str(r[0]) for r in conn.execute("SELECT id FROM memories")}
        inserted=conflicts=0
        topics={str(r[0]) for r in conn.execute("SELECT topic_key FROM memories WHERE topic_key IS NOT NULL")} if "topic_key" in tcols else set()
        for r in srows:
            h=_hash(str(r.get("content") or ""))
            if h in existing:continue
            row={c:r.get(c) for c in tcols}
            if str(row.get("id")) in ids:row["id"]=f"merge-{h[:16]}"
            if "content_hash" in tcols:row["content_hash"]=h
            if row.get("topic_key") and str(row["topic_key"]) in topics:
                conflicts+=1;row["topic_key"]=str(row["topic_key"])+":merge-conflict"
            cols=list(row);conn.execute(
              f"INSERT INTO memories({','.join(cols)}) VALUES({','.join('?'*len(cols))})",
              [row[c] for c in cols]);inserted+=1;existing.add(h);ids.add(str(row["id"]))
        conn.commit()
        integrity=conn.execute("PRAGMA integrity_check").fetchone()[0]
        after=conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
    finally:conn.close()
    os.chmod(out,0o600)
    return {**before,"out":str(out),"backup":str(backup),"backup_mode":"600",
      "inserted":inserted,"topic_conflicts_marked":conflicts,"after_rows":after,
      "integrity":integrity,"rollback":f"restore {backup} over copy; reali intatti"}


def _sqlite_backup(source:Path,dest:Path)->None:
    dest.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    src=sqlite3.connect(f"file:{source}?mode=ro",uri=True)
    dst=sqlite3.connect(dest)
    try:
        src.backup(dst)
        integrity=dst.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity!="ok": raise RuntimeError(f"backup integrity {integrity}")
    finally:
        dst.close();src.close()
    os.chmod(dest,0o600)

def apply_real(source:Path|str,target:Path|str,state_dir:Path|str|None=None)->dict[str,Any]:
    """Merge reale additive con backup600, verifica e replace atomico.

    Il chiamante deve aver raccolto la conferma operator. La funzione non
    cancella righe: inserisce nella copia solo contenuti con hash assente
    dal target e sostituisce il target solo dopo integrity/conteggi ok.
    """
    source,target=Path(source),Path(target)
    if source.resolve()==target.resolve(): raise ValueError("source e target devono differire")
    before=plan(source,target)
    state=Path(state_dir).expanduser() if state_dir else Path.home()/".local/state/fangbridge"
    state.mkdir(parents=True,exist_ok=True,mode=0o700);os.chmod(state,0o700)
    stamp=time.strftime('%Y%m%d-%H%M%S')
    backup=state/f"memory-before-merge-{stamp}.db"
    work=state/f"memory-merge-work-{stamp}.db"
    if backup.exists() or work.exists(): raise FileExistsError("backup/work gia esistenti per timestamp")
    _sqlite_backup(target,backup)
    _sqlite_backup(target,work)
    # Riusa la logica additive provata su copia separata. Il suo backup
    # aggiuntivo resta come seconda copia pre-merge verificata.
    merged=apply_copy(source,work,state/f"memory-merge-result-{stamp}.db")
    result=Path(str(merged["out"]))
    conn=sqlite3.connect(f"file:{result}?mode=ro",uri=True)
    try:
        integrity=conn.execute("PRAGMA integrity_check").fetchone()[0]
        after_rows=conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
    finally:conn.close()
    expected=int(before["target_rows"])+int(merged["inserted"])
    if integrity!="ok" or after_rows!=expected:
        raise RuntimeError(f"verifica merge fallita integrity={integrity} rows={after_rows} expected={expected}")
    # Normalizza la copia a journal DELETE prima del replace: nessun WAL
    # della vecchia inode deve essere riapplicato alla nuova.
    conn=sqlite3.connect(result)
    try:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        conn.execute("PRAGMA journal_mode=DELETE")
        conn.commit()
    finally:conn.close()
    for suffix in ("-wal","-shm"):
        side=Path(str(result)+suffix)
        if side.exists(): side.unlink()
    os.chmod(result,0o600)
    fd=os.open(result,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    # WAL target deve essere vuoto: se contiene dati non checkpointati,
    # fermarsi invece di perderli con la sostituzione dell'inode.
    wal=Path(str(target)+"-wal")
    if wal.exists() and wal.stat().st_size:
        raise RuntimeError("target WAL non vuoto: checkpoint richiesto prima di apply-real")
    os.replace(result,target)
    os.chmod(target,0o600)
    for suffix in ("-wal","-shm"):
        side=Path(str(target)+suffix)
        if side.exists(): side.unlink()
    dirfd=os.open(target.parent,os.O_RDONLY)
    try:os.fsync(dirfd)
    finally:os.close(dirfd)
    verify=plan(source,target)
    return {**before,"real_apply":True,"backup":str(backup),"backup_mode":"600",
      "copy_backup":merged["backup"],"inserted":merged["inserted"],
      "topic_conflicts_marked":merged["topic_conflicts_marked"],
      "after_rows":after_rows,"integrity":integrity,
      "new_by_hash_after":verify["new_by_hash"],
      "rollback":f"restore {backup} over {target} with services stopped; backup mode600"}
