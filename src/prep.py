import json,sys,os,collections as C
REPO=os.environ.get('AFFINA_REPO','./affina-dashboard-main').rstrip('/')+'/'
sys.path.insert(0,REPO+'lib')
from kenh_lib import nhom_kenh
B=REPO
D=json.load(open(B+'data.json'));A=json.load(open(B+'agents.json'));meta=json.load(open(B+'meta.json'))
GN={'Core':'Core','TSA':'Telesales (TSA)','Neo':'Neo','SME':'SME','Digital':'Digital','Đối tác':'Đối tác','H.O':'HO'}
def grp(ch):return GN.get(nhom_kenh(ch),'Khác')
dic={k:{} for k in('ch','lb','sp','q3','q2','q1','nbh')}
def e(k,v):
    v=(v or '').strip() if isinstance(v,str) else ''
    if v in('','(trống)','nan','None','NaN'):v='(Chưa gán)' if k[0]=='q' else '(Chưa xác định)'
    return dic[k].setdefault(v,len(dic[k]))
ok=lambda h:h not in(None,'','-','(trống)','nan')
# agents
bysc={a['sc']:i for i,a in enumerate(A) if a['sc']};nm=C.defaultdict(list)
for i,a in enumerate(A):nm[a['name']].append(i)
byn={k:v[0] for k,v in nm.items() if len(v)==1}
q2s={a['q2'] for a in A}
L3={'GĐKD CC','GDPTKD','GDPTKD - HOBD','CD','SED','MANAGER','CEO','BOD','HEAD'};L2={'SD','RMD','TEAMLEAD','QUẢN LÝ TEAMLEAD','BDD'};L1={'SM','RMM','BDM','QUẢN LÝ','CẤP 1','CẤP 2'}
def tier(a):
    c=a['cd'].upper()
    if c in L3:return 3
    if c in L2:return 2
    if c in L1:return 1
    if c in('QLKD','QLKD CC'):return 2 if a['name'].title() in {x.title() for x in q2s} else 1
    return 0
mi=lambda s:int(s[:4])*12+int(s[5:7])-1 if s else 0
AG=[[e('ch',a['ch']),-1,-1,e('q3',a['q3']),e('q2',a['q2']),e('q1',a['q1']),tier(a),mi(a['sm']),mi(a['tm']),a['inf']] for a in A]
chg={}
for a in A:chg[a['ch']]=grp(a['ch'])
R=[];seen={};N=[];ns={};miss=0
for r in D:
    if r.get('cc')==2 or not r.get('d'):continue
    ym=mi(r['d'][:7]);day=int(r['d'][8:10]);ch=r['ch'];chg[ch]=grp(ch)
    ai=bysc.get(r.get('sc'),byn.get((r.get('sn') or '').upper(),-1))
    if ai<0:miss+=1
    on=1 if r.get('ng') in('Cả 2','Chỉ DB','Chờ cấp') else 0
    row=[e('ch',ch),e('lb',r['lbh']),e('sp',r['sp']),e('q3',r['q3']),e('q2',r['q2']),e('q1',r['q1']),ym,day,round(r['phi']),on,1 if r.get('cc')==1 else 0,1 if r.get('tt')=='Tái tục' else 0,ai,e('nbh',r['nbh'])]
    h=r.get('hd');p=r.get('pbh')
    if ok(h) and ok(p):
        k=(h,p,ym,row[10])
        if k in seen:R[seen[k]][8]+=row[8];continue
        seen[k]=len(R)
    R.append(row)
    if r.get('cc') is None and r.get('em') and r.get('rn') in(0,1) and ok(h) and ok(p) and r['em']<='2026-12':
        k=(h,p)
        if k in ns:
            x=N[ns[k]];x[7]+=round(r['phi']);x[8]=max(x[8],r['rn'])
        else:
            ns[k]=len(N);N.append(row[:6]+[mi(r['em']),round(r['phi']),r['rn']])
dl={k:list(v) for k,v in dic.items()}
asof=max(r['d'] for r in D if r.get('d'))
out={'dic':dl,'chg':{str(dic['ch'][k]):v for k,v in chg.items() if k in dic['ch']},'R':R,'N':N,'A':AG,'an':[a['name'].title() for a in A],'asof':asof,'upd':meta['capdon_mtime']}
s=json.dumps(out,ensure_ascii=False,separators=(',',':'))
open('build/data.js','w').write(s)
print(len(R),len(N),len(AG),len(s)//1024,'KB','no-agent rows',miss,asof)
print(collections:=C.Counter(a[6] for a in AG if a[9]))
print(sum(x[8] for x in R)/1e9, C.Counter(chg.values()))
# sanity renewal
m=C.defaultdict(lambda:[0,0,0,0])
for x in N:
    t=m[x[6]];t[0]+=1;t[1]+=x[8];t[2]+=x[7];t[3]+=x[7]*x[8]
for k in sorted(m)[-16:-1]:t=m[k];print(k//12,k%12+1,t[0],round(t[1]/t[0]*100,1),round(t[3]/t[2]*100,1))
