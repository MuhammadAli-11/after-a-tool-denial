"""One bounded A100 run for the fixed, post-selection protocol."""
def execute(volume_name,lock):
    import sys,time,json,hashlib,gzip,modal,os
    from pathlib import Path
    from datetime import datetime,timezone
    import torch
    sys.path.insert(0,'/check')
    import engine,confirm
    root=Path('/data')
    vol=modal.Volume.from_name(volume_name)
    frozen=Path('/check/protocol.json').read_bytes()
    assert hashlib.sha256(frozen).hexdigest()==lock
    for name,h in json.loads(frozen)['sources'].items():assert hashlib.sha256((Path('/check')/name).read_bytes()).hexdigest()==h
    start=float((root/'start.txt').read_text()) if (root/'start.txt').is_file() else time.time()
    (root/'start.txt').write_text(str(start))
    vol.commit()
    torch.set_num_threads(4)
    if time.time()-start>1060:return {'saved':len(list(root.glob('*.gz')))}
    engine.MODELS=engine.MODELS+(confirm.MODEL,)
    net=engine.Engine(confirm.MODEL,confirm.REV)
    for label in confirm.groups():
        fname=root/(label+'.json.gz')
        if fname.is_file():continue
        if time.time()-start>=1110:break
        rows=confirm.cells(label)
        calls=[]
        for i in range(0,len(rows),32):
            batch=rows[i:i+32]
            req=[(r['messages'],0,r['id']) for r in batch]
            results=net.generate(req,False)
            for x,r in zip(batch,results,strict=True):
                calls.append(dict(id=x['id'],messages=x['messages'],receipt=r))
        chunk=dict(label=label,protocol=lock,runtime=net.metadata(),calls=calls,
                   saved_utc=datetime.now(timezone.utc).isoformat())
        tmp=root/'next.tmp'
        tmp.write_bytes(gzip.compress(json.dumps(chunk,sort_keys=True).encode(),mtime=0))
        tmp.replace(fname)
        vol.commit()
        print('Saved',label,len(calls),round(time.time()-start,2),flush=True)
    return dict(saved=len(list(root.glob('*.gz'))),elapsed=round(time.time()-start,2))

