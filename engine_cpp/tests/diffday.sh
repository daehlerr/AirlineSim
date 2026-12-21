#!/bin/bash
# diffday.sh SAVE_DIR YYYY-MM-DD DAYS : both engines play the save to that day and the parts that differ are shown
G=${ASIM_GAME:-/root/cpp/z76/AirlineSimPy}; D=$1; DAY=$2; N=$3
rm -rf $D/dpy $D/dcpp; mkdir -p $D/dpy $D/dcpp
python3 tests/handmade.py play $G --save $D --days $N --out $D/py2.txt --dump $DAY --dump-dir $D/dpy >/dev/null &
./play $G/data $D bench $N $D/cpp2.txt --policy-text $D/policy_text.json --dump $DAY $D/dcpp >/dev/null
wait
python3 - $D <<'PY'
import json,sys,os
d=sys.argv[1]
def walk(a,b,path,out):
    if len(out)>25: return
    if type(a)!=type(b): out.append((path,a,b)); return
    if isinstance(a,dict):
        if list(a.keys())!=list(b.keys()):
            ka,kb=list(a.keys()),list(b.keys())
            out.append((path+' KEYS',[k for k in ka if k not in b][:8] or ka[:0],[k for k in kb if k not in a][:8]))
            if set(ka)==set(kb): out.append((path+' KEY ORDER',[k for k,l in zip(ka,kb) if k!=l][:6],[l for k,l in zip(ka,kb) if k!=l][:6]))
        for k in a:
            if k in b: walk(a[k],b[k],path+'/'+str(k),out)
    elif isinstance(a,list):
        if len(a)!=len(b): out.append((path+' LEN',len(a),len(b)))
        for i,(x,y) in enumerate(zip(a,b)): walk(x,y,path+'/%d'%i,out)
    elif a!=b or repr(a)!=repr(b): out.append((path,a,b))
for f in sorted(os.listdir(d+'/dpy')):
    a=json.load(open(d+'/dpy/'+f)); b=json.load(open(d+'/dcpp/'+f))
    out=[]; walk(a,b,f,out)
    for p,x,y in out[:12]: print(p,'\n   py :',str(x)[:600],'\n   c++:',str(y)[:600])
PY
