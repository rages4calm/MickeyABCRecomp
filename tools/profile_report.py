import array
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
data=array.array('I');data.frombytes((ROOT/'work/profile.bin').read_bytes())
names={b['segment']*16+b['offset']:f"{b['segment']:04X}:{b['offset']:04X}" for b in json.loads((ROOT/'generated/catalog.json').read_text())}
for hits,where in sorted(((hits,names.get(i,hex(i))) for i,hits in enumerate(data) if hits),reverse=True)[:20]:print(where,hits)
