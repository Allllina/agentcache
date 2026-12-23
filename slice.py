"""Use simplified JSONL to check all four PrefixSim implementations on a common sample."""
import json,struct,numpy as np
with open("data/180151.bin","rb") as f,open("data/sample.jsonl","w") as o:
 for i in range(5000):
    a,e,p,n=struct.unpack('<qqii',f.read(24))
    hashes=np.frombuffer(f.read(4*n),dtype='<u4').tolist()
    print(json.dumps(dict(timestamp=e/1e6,hash_ids=hashes)),file=o)
