"""M1-A investigation tool: reconcile M1 Tune Security Permissions > Data Items
"Export All" (CSV: Security Group, Name, Type) against the firmware dictionary
(TuneConfig XML). Names in the export are display abbreviations, so the
comparison is by (type, security group) counts; group = item Tags in canonical order.
Same-application corroboration of inventory completeness, not of values.

With ABBREV.maf (M1 Tune's abbreviation table, AppData/Local/MoTeC/Abbreviations)
each dictionary path is rendered to its display name (path components joined,
trailing "Value" dropped, acronyms then word abbreviations applied) and the
inventory is also matched strictly one-to-one by (type, display name).

Usage: python -I m1_compare_dataitems.py TUNECONFIG.xml DATAITEMS.csv [ABBREV.maf]
"""
import xml.etree.ElementTree as ET,collections,csv,sys,json
tc,f=sys.argv[1],sys.argv[2]
root=ET.parse(tc).getroot()
ORDER=['Engine','Vehicle','Normal','Setup','Tune','Advanced','Diagnostic','Pin','Input','Output','Resource','Feature']
TYPE={'Parameter':'Parameter','CalibrationParameter':'Parameter','Calibration':'Parameter','Table':'Table','CalibrationTable':'Table',
      'IOResourceParameter':'IOResourceName','IOResourceConstant':'IOResourceName','Channel':'Channel','CalibrationChannel':'Channel'}
dic=collections.Counter(); detail=collections.defaultdict(collections.Counter)
names=collections.Counter()
def walk(e,path=()):
    for c in e:
        k=c.tag[8:] if c.tag.startswith('BuiltIn.') else None
        here=path+((c.get('Name'),) if k and c.get('Name') else ())
        if k in TYPE:
            names[(TYPE[k],here)]+=1
            p=c.find('Properties'); tg=p.find('Tags') if p is not None else None
            tags=set((tg.text or '').strip().split(',')) if tg is not None and tg.text else set()
            grp=' '.join(w for w in ORDER if w in tags)
            dic[(TYPE[k],grp)]+=1; detail[(TYPE[k],grp)][k]+=1
        walk(c,here)
walk(root)
rows=list(csv.reader(open(f,encoding='utf-8-sig')))
h=[i for i,r in enumerate(rows) if r[:3]==['Security Group','Name','Type']][0]
exp=collections.Counter((r[2],r[0]) for r in rows[h+1:] if len(r)>=3)
tot=collections.Counter(); out=[]
for key in sorted(set(dic)|set(exp)):
    a,b=dic.get(key,0),exp.get(key,0); tot[(key[0],'dict')]+=a; tot[(key[0],'export')]+=b
    if a!=b: out.append((key,a,b,dict(detail.get(key,{}))))
for t in ('Parameter','Table','IOResourceName','Channel'): print(t,'dict',tot[(t,'dict')],'export',tot[(t,'export')])
print('groups differing:',len(out))
for o in out: print(' ',o)

if len(sys.argv)>3:
    ab=ET.parse(sys.argv[3]).getroot()
    acr=sorted(((a.get('K'),a.get('V')) for a in ab.iter('Acronym')),key=lambda t:-len(t[0]))
    abv={a.get('K'):a.get('V') for a in ab.iter('Abbrev')}
    import re
    def disp(path,use_acr=True):
        parts=list(path)
        if len(parts)>1 and parts[-1]=='Value': parts=parts[:-1]
        t=' '.join(parts)
        for k,v in (acr if use_acr else []): t=re.sub(r'(?<![A-Za-z0-9])'+re.escape(k)+r'(?![A-Za-z0-9])',v,t)
        return ' '.join(abv.get(w,w) for w in t.split(' '))
    # Strict one-to-one matching (corrective round): every dictionary item and every
    # export row is consumed at most once. Pass 1 uses the acronym rendering, pass 2
    # the no-acronym rendering of the items still unmatched. The earlier version added
    # the no-acronym alternative to the pass-1 count and could count an item twice.
    en=collections.Counter((r[2],r[1]) for r in rows[h+1:] if len(r)>=3)
    res={}
    for t in ('Parameter','Table','IOResourceName','Channel'):
        e=collections.Counter({k[1]:v for k,v in en.items() if k[0]==t})
        items=[(pth,n) for (tt,pth),n in names.items() if tt==t]
        d1=collections.Counter(); 
        for pth,n in items: d1[disp(pth)]+=n
        m1=e & d1; e1=e-m1; left=collections.Counter()
        rem=d1-m1
        for pth,n in items:
            k=disp(pth)
            take=min(n,rem[k])
            if take: left[(pth,k)]+=take; rem[k]-=take
        d2=collections.Counter()
        for (pth,k),n in left.items(): d2[disp(pth,False)]+=n
        m2=e1 & d2; e2=e1-m2
        d_un=[]; rem2=d2-m2
        for (pth,k),n in left.items():
            k2=disp(pth,False); take=min(n,rem2[k2])
            if take: d_un.append('.'.join(pth)); rem2[k2]-=take
        res[t]={'export':sum(e.values()),'dict':sum(d1.values()),'matched_acronym':sum(m1.values()),
                'matched_no_acronym':sum(m2.values()),'export_unmatched':sorted(e2.elements())[:15],
                'export_unmatched_n':sum(e2.values()),'dict_unmatched':sorted(d_un)[:15],'dict_unmatched_n':len(d_un)}
    for t,r in res.items(): print('names',t,r)
