"""Estado local sin datos bancarios; escritura atómica por el proceso replicador."""
import json
import os
from pathlib import Path
from datetime import datetime, timezone
ROOT = Path(__file__).resolve().parents[3] / 'data' / 'espejo'
STATE = ROOT / 'estado.json'
REQUEST = ROOT / 'solicitud'

def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')

def estado():
    try:
        return json.loads(STATE.read_text())
    except (OSError,ValueError):
        return {'direcciones':{},'historial':[]}

def actualizar(direction, ok, info):
    state=estado(); previous=state['direcciones'].get(direction,{})
    event={'direccion':direction,'ok':ok,'hora':now(),'detalle':info if not ok else 'Instantánea verificada'}
    current={**previous,**event}
    if ok: current.update(ultima_ok=event['hora'],registros=info['registros'],sha256=info['sha256'],capturado=info['capturado'])
    state['direcciones'][direction]=current
    state['historial']=[event]+state['historial'][:99]
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    tmp=STATE.with_suffix('.tmp')
    with os.fdopen(os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600),'w') as f: json.dump(state,f)
    os.replace(tmp,STATE)

def solicitar():
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    REQUEST.touch(mode=0o600)
