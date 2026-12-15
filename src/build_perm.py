"""Build dashboard PHÂN QUYỀN: mỗi người một gói dữ liệu riêng, mã hóa bằng mật khẩu của chính họ.
Cấp 1/2/3 chỉ giải mã được dữ liệu team của mình (người đó nằm trong chuỗi Cấp 1/2/3 của dòng dữ liệu).
Tài khoản 'admin' (Ban lãnh đạo) xem toàn bộ.
Chạy: python src/build_perm.py [nhanvien_phancap.xlsx]      (đọc build/data.js do update_delta.py tạo)
Ra:   dist/index.html  và  dist/d_<mã>.pack (gộp mọi gói)   -> đưa index.html + d_*.pack (2 file) lên hosting
      credentials/users.json (mật khẩu, GIỮ KÍN, không đưa lên web)  và  credentials/danh_sach_tai_khoan.xlsx"""
import json,os,re,sys,gzip,base64,hashlib,secrets,io,shutil,unicodedata as U,collections as C
import pandas as pd
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from PIL import Image
sys.path.insert(0,os.path.dirname(__file__))
from hr_map import canon
ITER=310000
HR_PATH=sys.argv[1] if len(sys.argv)>1 else os.environ.get('AFFINA_HR','./nhanvien_phancap.xlsx')
full=json.load(open('build/data.js'))
# ---------- thi đua (Bảng thành tích Affina): contest693.json do contest/build_contest.py của repo affina-dashboard sinh ra ----------
# Cùng một bản cho mọi tài khoản (bảng xếp hạng toàn công ty, SĐT chỉ còn 4 số cuối), nằm TRONG gói đã mã hóa nên không lộ ra trang public.
CT_PATH=os.environ.get('AFFINA_CONTEST','build/contest693.json')
CT=json.load(open(CT_PATH,encoding='utf-8')) if os.path.exists(CT_PATH) else None
print('thi đua:',('CVKD %d · TP %d · GĐ %d · tháng %s'%(len(CT['d693']),len(CT['tp']),len(CT['gd']),CT['meta']['thang'])) if CT else 'KHÔNG có '+CT_PATH+' (tab Thi đua chỉ còn Ngắn hạn + Hall of Fame)')
# ---------- khóa so khớp tên (bỏ chức danh, bỏ ·mã, chuẩn hóa dấu thanh) ----------
TONE=[('ùy','uỳ'),('úy','uý'),('ủy','uỷ'),('ũy','uỹ'),('ụy','uỵ'),('òa','oà'),('óa','oá'),('ỏa','oả'),('õa','oã'),('ọa','oạ')]
def key(v):
    if not isinstance(v,str) or re.search(r'^\(Chưa|Chưa phân cấp|Ban điều hành',v):return None
    v=re.sub(r'\s*·\d+\s*$','',v);v=re.sub(r'\s*\([^()]*\)\s*$','',v)
    v=re.sub(r'\s+',' ',U.normalize('NFC',v)).strip().lower()
    for a,b in TONE:v=v.replace(a,b)
    return v
def norm_id(s):
    s=str(s).strip();return s.lstrip('0') if s.isdigit() else s.lower()
def fname(uid):return hashlib.sha256(('affina:'+norm_id(uid)).encode()).hexdigest()[:24]
dic=full['dic'];R=full['R'];N=full['N'];A=full['A'];AN=full['an'];QT=full['qt'];KD=full.get('K') or [None]*len(R)
LAB={q:[key(v) for v in dic[q]] for q in('q3','q2','q1')}
# chỉ mục ngược: khóa tên -> các dòng / đại lý có người đó trong chuỗi Cấp 1/2/3
def inv(rows):
    m=C.defaultdict(set)
    for i,x in enumerate(rows):
        for q,c in(('q3',3),('q2',4),('q1',5)):
            k=LAB[q][x[c]]
            if k:m[k].add(i)
    return m
IR,IA,IN=inv(R),inv(A),inv(N)
# ---------- danh sách tài khoản từ Excel phân cấp ----------
hr=pd.read_excel(HR_PATH,sheet_name='Dữ liệu phân cấp',dtype=str)
hr=hr[hr['Vai trò chuẩn hóa'].isin(['Cấp 1 · VCD/SBDD','Cấp 2 · BDD','Cấp 3 · BDM'])&(hr['Trạng thái']!='Đã xóa')&~hr['Họ tên'].str.contains('test',case=False,na=False)]
people=[]
for _,r in hr.iterrows():
    code=norm_id(r['Mã code sale']);people.append(dict(id=code,code=str(r['Mã code sale']),name=canon(r['Họ tên']),role=r['Vai trò chuẩn hóa'],title=str(r['Chức danh']),ch=str(r['Channel']),st=str(r['Trạng thái'])))
# Nhân sự chưa có trong Excel phân cấp nhưng đã được xác nhận (VCD mới)
for _x in [dict(code='0396527686',name='Nguyễn Trọng Hiếu',role='Cấp 1 · VCD/SBDD',title='VCD',ch='AFFINA_Neo',st='1')]:
    if norm_id(_x['code']) not in {q['id'] for q in people}:people.append(dict(_x,id=norm_id(_x['code'])))
byk=C.defaultdict(list)
for p in people:byk[key(p['name'])].append(p['id'])
# ---------- mật khẩu: giữ ổn định giữa các lần build ----------
os.makedirs('credentials',exist_ok=True)
CP='credentials/users.json';cred=json.load(open(CP)) if os.path.exists(CP) else {}
AL='ABCDEFGHJKMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789'
newpw=lambda:''.join(secrets.choice(AL) for _ in range(10))
def get_pw(uid,**kw):
    if uid not in cred:cred[uid]=dict(pw=os.environ.get('AFFINA_ADMIN_PW') if uid=='admin' and os.environ.get('AFFINA_ADMIN_PW') else newpw())
    cred[uid].update(kw);return cred[uid]['pw']
# ---------- cắt dữ liệu theo phạm vi ----------
def scoped(rs,as_,ns,title):
    keepA=set(as_);ref={}
    for i in rs:
        ai=R[i][12]
        if ai>=0 and ai not in keepA and ai not in ref:ref[ai]=(R[i][3],R[i][4],R[i][5])
    olds=sorted(keepA|set(ref));amap={o:n for n,o in enumerate(olds)}
    A2=[]
    for o in olds:
        a=list(A[o])
        if o in ref:a[3],a[4],a[5]=ref[o]            # đại lý chỉ xuất hiện qua đơn: gắn nhãn theo đơn, không lộ nhãn team khác
        A2.append(a)
    R2=[list(R[i]) for i in sorted(rs)];N2=[list(N[i]) for i in sorted(ns)]
    for x in R2:x[12]=amap.get(x[12],-1)
    D2=dict(dic={k:list(dic[k]) for k in('ch','lb','sp','nbh')},chg=full['chg'],asof=full['asof'],upd=full['upd'],note=full.get('note',''),lg0=full.get('lg0'),an=[AN[o] for o in olds],qt={},scope=dict(t=title))
    D2['dic'].update(q3=[],q2=[],q1=[]);D2['qt']={'q3':[],'q2':[],'q1':[]}
    for q,c in(('q3',3),('q2',4),('q1',5)):
        mp={}
        for X in(R2,A2,N2):
            for x in X:
                o=x[c]
                if o not in mp:mp[o]=len(mp);D2['dic'][q].append(dic[q][o]);D2['qt'][q].append(QT[q][o])
                x[c]=mp[o]
    D2['R']=R2;D2['N']=N2;D2['A']=A2;D2['K']=[KD[i] for i in sorted(rs)]
    if CT:D2['ct']=CT
    return D2
def blob(D2,pw):
    salt,iv=os.urandom(16),os.urandom(12)
    k=PBKDF2HMAC(algorithm=hashes.SHA256(),length=32,salt=salt,iterations=ITER).derive(pw.encode())
    return salt+iv+AESGCM(k).encrypt(iv,gzip.compress(json.dumps(D2,ensure_ascii=False,separators=(',',':')).encode(),9),None)
BL={}   # tên-băm -> gói đã mã hóa; cuối cùng gộp thành 1 file d_<mã>.pack (ít file, dễ up GitHub)
rows_out=[];skipped=[];sizes=[]
# admin: toàn bộ
pw=get_pw('admin',name='Ban lãnh đạo',role='Toàn công ty')
D2=dict(full);D2['scope']=dict(t='Toàn công ty')
if CT:D2['ct']=CT
BL[fname('admin')]=blob(D2,pw);rows_out.append(['admin','Ban lãnh đạo','Toàn công ty','','',pw,len(R),'Xem toàn bộ'])
for p in people:
    k=key(p['name'])
    rs,as_,ns=IR.get(k,set()),IA.get(k,set()),IN.get(k,set())
    if not rs and not as_:skipped.append(p);continue
    dup=len(byk[k])>1
    title=f"{p['name']} ({p['title']})"
    D2=scoped(rs,as_,ns,title)
    D2['scope']['tier']={'Cấp 1 · VCD/SBDD':3,'Ban điều hành':3,'Cấp 2 · BDD':2,'Cấp 3 · BDM':1}.get(p['role'],0)
    pw=get_pw(p['id'],name=p['name'],role=p['role'])
    b=blob(D2,pw);BL[fname(p['id'])]=b;sizes.append(len(b))
    rows_out.append([p['code'],p['name'],p['role'],p['title'],p['ch'],pw,len(rs),('Trùng tên với '+str(len(byk[k])-1)+' người khác cùng cấp/khác cấp: dữ liệu có thể gộp' if dup else '')])
valid={'admin'}|{p['id'] for p in people if p not in skipped}
cred={k:v for k,v in cred.items() if k in valid}                 # người rời đi/mất quyền: bỏ khỏi danh sách (mật khẩu cũ vô hiệu)
json.dump(cred,open(CP,'w'),ensure_ascii=False,indent=1)
pd.DataFrame(rows_out,columns=['Mã nhân sự (đăng nhập)','Họ tên','Vai trò','Chức danh','Kênh','Mật khẩu','Số dòng dữ liệu','Ghi chú']).to_excel('credentials/danh_sach_tai_khoan.xlsx',index=False)
# ---------- gộp tất cả gói vào 1 file pack (xáo thứ tự), mục lục nhúng trong index.html ----------
import glob,time
names=list(BL);secrets.SystemRandom().shuffle(names);IDX={};off=0;buf=io.BytesIO()
for n in names:IDX[n]=[off,len(BL[n])];buf.write(BL[n]);off+=len(BL[n])
PACK='d_%s.pack'%time.strftime('%Y%m%d%H%M%S')
old=sorted(glob.glob('dist/d_*.pack'),key=os.path.getmtime)
for f in old[:-1]:os.remove(f)                     # giữ lại 1 bản trước để người đang mở trang cũ không bị lỗi
shutil.rmtree('dist/d',ignore_errors=True)
open('dist/'+PACK,'wb').write(buf.getvalue())
# ---------- trang đăng nhập (shell, không chứa dữ liệu) ----------
tpl=open('src/template.html',encoding='utf-8').read().replace('/*TITLES*/{}',open('src/titles.json',encoding='utf-8').read(),1)
s0=tpl.index('<script>\nconst D=');body=tpl[s0+len('<script>\n'):tpl.index('</script></body>')]
body=body.replace('const D=/*DATA*/,dic=D.dic,','const dic=D.dic,',1);assert 'const dic=D.dic' in body
b64=lambda x:base64.b64encode(x).decode()
logo='data:image/png;base64,'+b64(open('assets/login_logo.png','rb').read())
css='''
#lg{position:fixed;inset:0;z-index:100;background:#eaeaf7;display:flex;align-items:center;justify-content:center;padding:20px;overflow:auto}
.lc{background:#fff;border-radius:14px;box-shadow:0 6px 28px rgba(60,60,140,.14);width:100%;max-width:560px;padding:40px 56px 44px;text-align:center}
.lc img{width:250px;max-width:75%;height:auto}.lc h2{margin:26px 0 24px;font-size:24px;color:#6b5bd2}
.lc label{display:block;text-align:left;font-weight:500;color:#6b7390;margin:14px 0 8px}
.pf{position:relative}.pf input{width:100%;height:50px;border:1px solid #d5d8e3;border-radius:8px;padding:0 52px 0 16px;font:inherit;font-size:16px;color:#16203a;outline:none;background:#fff}.pf input:focus{border:2px solid #1a5fc4;padding-left:15px}
.pf button{position:absolute;right:10px;top:50%;transform:translateY(-50%);border:0;background:none;cursor:pointer;color:#777;padding:6px;display:flex}
#er{min-height:22px;margin:10px 0 6px;color:#d6334a;font-size:13px;text-align:left}
#go{width:100%;height:54px;border:0;border-radius:8px;background:#b3b0e6;color:#fff;font:inherit;font-size:18px;font-weight:600;cursor:not-allowed;transition:background .15s}#go.on{background:#6b5bd2;cursor:pointer}#go.on:hover{background:#5a49c4}
.shk{animation:shk .3s}@keyframes shk{25%{transform:translateX(-7px)}75%{transform:translateX(7px)}}
#lo{position:fixed;right:14px;bottom:12px;z-index:50;border:1px solid #d5d8e3;background:#fff;border-radius:8px;padding:7px 12px;font:inherit;font-size:12px;color:#6b7390;cursor:pointer;opacity:.85}#lo:hover{opacity:1}
'''
html='''<div id="lg"><div class="lc" id="lcd"><img src="%s" alt="Affina"><h2>Đăng nhập</h2>
<label for="uid">Mã nhân sự</label><div class="pf"><input id="uid" type="text" autocomplete="username" inputmode="text" autofocus></div>
<label for="pw">Mật khẩu</label><div class="pf"><input id="pw" type="password" autocomplete="current-password"><button type="button" id="eye" aria-label="Hiện / ẩn mật khẩu"><svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor"><path id="ey" d="M12 4.5C7 4.5 2.7 7.6 1 12c1.7 4.4 6 7.5 11 7.5s9.3-3.1 11-7.5c-1.7-4.4-6-7.5-11-7.5zM12 17a5 5 0 110-10 5 5 0 010 10zm0-8a3 3 0 100 6 3 3 0 000-6z"/></svg></button></div>
<div id="er"></div><button id="go" type="button">Đăng nhập</button></div></div>'''%logo
js='''const ITER=%d;
const b64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
const nid=s=>{s=String(s).trim();return /^\\d+$/.test(s)?s.replace(/^0+/,''):s.toLowerCase()};
const IDX=%s,PACK=%s;
async function fn(id){const h=await crypto.subtle.digest('SHA-256',new TextEncoder().encode('affina:'+nid(id)));return [...new Uint8Array(h)].map(x=>x.toString(16).padStart(2,'0')).join('').slice(0,24)}
async function unlock(id,pw){const e=IDX[await fn(id)];if(!e)throw new Error('nf');const r=await fetch(PACK,{headers:{Range:'bytes='+e[0]+'-'+(e[0]+e[1]-1)},cache:'no-store'});if(!r.ok)throw new Error('nf');let u=new Uint8Array(await r.arrayBuffer());if(u.length!=e[1])u=u.slice(e[0],e[0]+e[1]);const km=await crypto.subtle.importKey('raw',new TextEncoder().encode(pw),'PBKDF2',false,['deriveKey']),k=await crypto.subtle.deriveKey({name:'PBKDF2',salt:u.slice(0,16),iterations:ITER,hash:'SHA-256'},km,{name:'AES-GCM',length:256},false,['decrypt']),p=await crypto.subtle.decrypt({name:'AES-GCM',iv:u.slice(16,28)},k,u.slice(28));return JSON.parse(await new Response(new Blob([p]).stream().pipeThrough(new DecompressionStream('gzip'))).text())}
const $l=s=>document.querySelector(s);let busy=0;
async function tryLogin(id,pw,auto){if(busy||!id||!pw)return;busy=1;if(!auto){$l('#go').textContent='Đang kiểm tra…';$l('#er').textContent=''}
 try{const D=await unlock(id,pw);try{sessionStorage.setItem('af_u',id);sessionStorage.setItem('af_k',pw)}catch(e){}$l('#lg').remove();$l('#app').style.display='block';
  const b=document.createElement('button');b.id='lo';b.textContent='Đăng xuất';b.onclick=()=>{try{sessionStorage.clear()}catch(e){}location.reload()};document.body.appendChild(b);boot(D)}
 catch(e){try{sessionStorage.clear()}catch(x){}if(!auto){$l('#er').textContent=location.protocol=='file:'?'Cần mở dashboard qua đường link web (không mở trực tiếp từ file).':'Mã nhân sự hoặc mật khẩu không đúng.';$l('#go').textContent='Đăng nhập';const c=$l('#lcd');c.classList.remove('shk');void c.offsetWidth;c.classList.add('shk')}}busy=0}
const chk=()=>$l('#go').classList.toggle('on',!!$l('#uid').value&&!!$l('#pw').value);
$l('#uid').oninput=chk;$l('#pw').oninput=chk;
const ent=e=>{if(e.key=='Enter')tryLogin($l('#uid').value,$l('#pw').value)};$l('#pw').onkeydown=ent;$l('#uid').onkeydown=ent;$l('#go').onclick=()=>tryLogin($l('#uid').value,$l('#pw').value);
$l('#eye').onclick=()=>{const p=$l('#pw');p.type=p.type=='password'?'text':'password';$l('#ey').style.opacity=p.type=='text'?.55:1};
try{const u=sessionStorage.getItem('af_u'),k=sessionStorage.getItem('af_k');if(u&&k)tryLogin(u,k,1)}catch(e){}
'''%(ITER,json.dumps(IDX,separators=(',',':')),json.dumps(PACK))
pre=tpl[:s0].replace('</style>',css+'</style>',1).replace('<body><div class="w">','<body>'+html+'<div id="app" style="display:none"><div class="w">',1)
out=pre+'<script>\nfunction boot(D){'+body+'}\n'+js+'</script></div></body></html>'
open('dist/affina_dashboard.html','w',encoding='utf-8').write(out);shutil.copy('dist/affina_dashboard.html','dist/index.html')
print('tài khoản:',len(rows_out),'(gồm admin) | bỏ qua vì không có dữ liệu:',len(skipped),'| trùng tên:',sum(1 for r in rows_out if r[7].startswith('Trùng')))
print('gói dữ liệu: tổng %.1f MB, lớn nhất %.0f KB, trung bình %.0f KB'%(sum(sizes)/1e6,max(sizes)/1e3,sum(sizes)/len(sizes)/1e3))
print('shell:',len(out)//1024,'KB')
