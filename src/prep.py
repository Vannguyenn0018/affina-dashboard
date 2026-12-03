import json,sys,os,collections as C
REPO=os.environ.get('AFFINA_REPO','./affina-dashboard-main').rstrip('/')+'/'
sys.path.insert(0,REPO+'lib')
from kenh_lib import nhom_kenh
B=REPO
import unicodedata as U,re
def canon(v):
    if not isinstance(v,str):return v
    v=re.sub(r'\s+',' ',U.normalize('NFC',v).strip())
    return v if v in('','(trống)') else ' '.join(w[:1].upper()+w[1:].lower() for w in v.split(' '))
D=json.load(open(B+'data.json'));A=json.load(open(B+'agents.json'))
for x in D:
    for f in('q3','q2','q1'):x[f]=canon(x.get(f))
for x in A:
    for f in('q3','q2','q1'):x[f]=canon(x.get(f));meta=json.load(open(B+'meta.json'))
GN={'Core':'Core','TSA':'Telesales (TSA)','Neo':'Neo','SME':'SME','Digital':'Digital','Đối tác':'Đối tác','H.O':'HO'}
def grp(ch):return GN.get(nhom_kenh(ch),'Khác')
dic={k:{} for k in('ch','lb','sp','q3','q2','q1','nbh')}
def e(k,v):
    v=(v or '').strip() if isinstance(v,str) else ''
    if v in('','(trống)','nan','None','NaN'):v='(Chưa gán)' if k[0]=='q' else '(Chưa xác định)'
    return dic[k].setdefault(v,len(dic[k]))
ok=lambda h:h not in(None,'','-','(trống)','nan')
# agents
bysc={}
for i,a in enumerate(A):
    if a['sc'] and (a['sc'] not in bysc or a['inf'] and not A[bysc[a['sc']]]['inf']):bysc[a['sc']]=i;nm=C.defaultdict(list)
for i,a in enumerate(A):nm[a['name']].append(i)
byn={k:v[0] for k,v in nm.items() if len(v)==1}
q2s={canon(a['q2']) for a in A}
from affina_mapping import tier,retier
from hr_map import HR
HRX=HR(os.environ.get('AFFINA_HR','./nhanvien_phancap.xlsx'))  # Excel phân cấp ĐÚNG: nguồn chính cho Cấp 1/2/3
STAT=C.Counter()
INFO={}
for a in sorted(A,key=lambda z:-z['inf']):INFO.setdefault(canon(a['name']),((a['cd'] or '').upper(),a['inf']))
INACT={n for n,(c,i) in INFO.items() if not i}
def deco(n):
    if not isinstance(n,str) or 'Chưa phân cấp' in n or 'Ban điều hành' in n:return n
    return HRX.label_by_name(n) or n
def trip(own,q1,q2,q3,ch,cur=False,sc=None):
    h=HRX.tiers(sc)
    if h:STAT['excel']+=1;return h
    STAT['du_phong']+=1   # mã code không có trong Excel (vd người bán đã nghỉ/khóa) -> cách cũ, nhãn vẫn gắn chức danh
    c=[(n,INFO[n][0] if n in INFO else None,h) for n,h in((own,0),(q1,1),(q2,2),(q3,3)) if isinstance(n,str)]
    return tuple(deco(x) for x in retier(c,f'{ch} – Chưa phân cấp',INACT if cur else frozenset()))
mi=lambda s:int(s[:4])*12+int(s[5:7])-1 if s else 0
AG=[]
for a in A:
    t3,t2,t1=trip(canon(a['name']),a['q1'],a['q2'],a['q3'],a['ch'],True,a.get('sc'))
    rl=HRX.role(a.get('sc'))
    AG.append([e('ch',a['ch']),-1,-1,e('q3',t3),e('q2',t2),e('q1',t1),rl if rl is not None else tier(a),mi(a['sm']),mi(a['tm']),a['inf']])
chg={}
for a in A:chg[a['ch']]=grp(a['ch'])
R=[];seen={};N=[];ns={};miss=0
for r in D:
    if r.get('cc')==2 or not r.get('d') or (r.get('phi') or 0)<=0:continue
    ym=mi(r['d'][:7]);day=int(r['d'][8:10]);ch=r['ch'];chg[ch]=grp(ch)
    ai=bysc.get(r.get('sc'),byn.get((r.get('sn') or '').upper(),-1))
    if ai<0:miss+=1
    t3,t2,t1=trip(canon(A[ai]['name']) if ai>=0 else None,r['q1'],r['q2'],r['q3'],ch,False,r.get('sc') or (A[ai].get('sc') if ai>=0 else None))
    on=1 if r.get('ng') in('Cả 2','Chỉ DB','Chờ cấp') else 0
    row=[e('ch',ch),e('lb',r['lbh']),e('sp',r['sp']),e('q3',t3),e('q2',t2),e('q1',t1),ym,day,round(r['phi']),on,1 if r.get('cc')==1 else 0,1 if r.get('tt')=='Tái tục' else 0,ai,e('nbh',r['nbh']),1]
    h=r.get('hd');p=r.get('pbh')
    if ok(h) and ok(p):
        k=(h,p,ym,row[10])
        if k in seen:R[seen[k]][8]+=row[8];R[seen[k]][14]+=1;continue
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
qt={k:[lv]*len(dl[k]) for k,lv in(('q3',3),('q2',2),('q1',1))}  # mọi giá trị trong ô đã đúng cấp theo mapping.retier
out={'qt':qt,'dic':dl,'chg':{str(dic['ch'][k]):v for k,v in chg.items() if k in dic['ch']},'R':R,'N':N,'A':AG,'an':[a['name'].title() for a in A],'asof':asof,'upd':meta['capdon_mtime']}
s=json.dumps(out,ensure_ascii=False,separators=(',',':'))
open('build/data.js','w').write(s)
print(len(R),len(N),len(AG),len(s)//1024,'KB','no-agent rows',miss,asof)
print(collections:=C.Counter(a[6] for a in AG if a[9]))
print('phan cap theo Excel:',STAT['excel'],'| du phong:',STAT['du_phong'],'| nguoi trong Excel:',HRX.n_people)
print(sum(x[8] for x in R)/1e9, C.Counter(chg.values()))
# sanity renewal
m=C.defaultdict(lambda:[0,0,0,0])
for x in N:
    t=m[x[6]];t[0]+=1;t[1]+=x[8];t[2]+=x[7];t[3]+=x[7]*x[8]
for k in sorted(m)[-16:-1]:t=m[k];print(k//12,k%12+1,t[0],round(t[1]/t[0]*100,1),round(t[3]/t[2]*100,1))
