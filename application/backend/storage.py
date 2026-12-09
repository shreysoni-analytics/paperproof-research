"""Single-user file storage. Each worker owns a new immutable job directory."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from time import sleep
import uuid

APP = Path(__file__).resolve().parents[1]


def now():
    return datetime.now(timezone.utc).isoformat()


def read(path):
    for attempt in range(12):
        try:
            return json.loads(path.read_text(encoding='utf-8'))
        except PermissionError:
            # A concurrent atomic replacement can briefly block opens on Windows.
            if os.name!='nt' or attempt==11:
                raise
            sleep(.025)


def write(path,data):
    temporary=path.with_name(f'.{path.name}.{uuid.uuid4().hex}.tmp')
    temporary.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    try:
        for attempt in range(32):
            try:
                os.replace(temporary,path)
                break
            except PermissionError:
                # A Windows reader may briefly hold the old file without delete sharing.
                if os.name!='nt' or attempt==31:
                    raise
                sleep(.025)
    finally:
        temporary.unlink(missing_ok=True)


def progress(folder,event,*,state='running',detail=None,capture_quality=None):
    path=folder/'state.json'
    data=read(path)
    data['state']=state
    tick={'name':event,'at':now()}
    if detail:
        tick['detail']=detail
    if capture_quality is not None:
        data['capture_quality']=capture_quality
    data['events'].append(tick)
    if state in ('completed','failed'):
        data['finished']=tick['at']
    if state=='failed':
        data['error']=detail or 'Analysis stopped.'
    write(path,data)
