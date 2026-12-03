import re,json,gzip,base64,os,io,sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from PIL import Image
# Chế độ --keep-data: chỉ cập nhật giao diện, giữ nguyên khối dữ liệu đã mã hóa trong dist hiện tại (không cần mật khẩu/data.js)
KEEP='--keep-data' in sys.argv
args=[x for x in sys.argv[1:] if not x.startswith('--')]
PW=args[0] if args else os.environ.get('AFFINA_PW')
assert KEEP or PW,'Thiếu mật khẩu: python src/build.py <mat_khau>  (hoặc --keep-data để giữ dữ liệu cũ)'
tpl=open('src/template.html',encoding='utf-8').read().replace('/*TITLES*/{}',open('src/titles.json',encoding='utf-8').read(),1)
if KEEP:
    import re as _re
    old=open('dist/affina_dashboard.html').read()
    m=_re.search(r'const ENC=\{s:"([^"]+)",i:"([^"]+)",c:"([^"]+)"\};',old);assert m,'Không tìm thấy khối ENC trong dist hiện tại'
    h=tpl
else:
    h=tpl.replace('/*DATA*/',open('build/data.js').read())
    open('build/plain_UNENCRYPTED.html','w').write(h)
    a=h.index('const D=')+8;b=h.index(',dic=D.dic,R=D.R')
    data=h[a:b]
# main script -> boot(D)
s0=h.index('<script>\nconst D=')
body=h[s0+len('<script>\n'):h.index('</script></body>')]
body=body.replace('const D=/*DATA*/,dic=D.dic,','const dic=D.dic,',1) if KEEP else body.replace('const D='+data+',dic=D.dic,','const dic=D.dic,',1)
assert 'const dic=D.dic' in body
b64=lambda x:base64.b64encode(x).decode()
if KEEP: S_,I_,C_=m.group(1),m.group(2),m.group(3)
else:
    salt=os.urandom(16);iv=os.urandom(12)
    key=PBKDF2HMAC(algorithm=hashes.SHA256(),length=32,salt=salt,iterations=200000).derive(PW.encode())
    ct=AESGCM(key).encrypt(iv,gzip.compress(data.encode(),9),None)
    S_,I_,C_=b64(salt),b64(iv),b64(ct)
buf=io.BytesIO(open('assets/login_logo.png','rb').read());logo='data:image/png;base64,'+b64(buf.getvalue())
css='''
#lg{position:fixed;inset:0;z-index:100;background:#eaeaf7;display:flex;align-items:center;justify-content:center;padding:20px;overflow:auto}
.lc{background:#fff;border-radius:14px;box-shadow:0 6px 28px rgba(60,60,140,.14);width:100%;max-width:560px;padding:44px 56px 48px;text-align:center}
.lc img{width:270px;max-width:75%;height:auto}.lc h2{margin:34px 0 34px;font-size:24px;color:#6b5bd2}
.lc label{display:block;text-align:left;font-weight:500;color:#6b7390;margin-bottom:8px}
.pf{position:relative}.pf input{width:100%;height:52px;border:1px solid #d5d8e3;border-radius:8px;padding:0 52px 0 16px;font:inherit;font-size:16px;color:#16203a;outline:none;background:#fff}.pf input:focus{border:2px solid #1a5fc4;padding-left:15px}
.pf button{position:absolute;right:10px;top:50%;transform:translateY(-50%);border:0;background:none;cursor:pointer;color:#777;padding:6px;display:flex}
#er{min-height:22px;margin:10px 0 6px;color:#d6334a;font-size:13px;text-align:left}
#go{width:100%;height:54px;border:0;border-radius:8px;background:#b3b0e6;color:#fff;font:inherit;font-size:18px;font-weight:600;cursor:not-allowed;transition:background .15s}#go.on{background:#6b5bd2;cursor:pointer}#go.on:hover{background:#5a49c4}
.shk{animation:shk .3s}@keyframes shk{25%{transform:translateX(-7px)}75%{transform:translateX(7px)}}
'''
html='''<div id="lg"><div class="lc" id="lcd"><img src="%s" alt="Affina"><h2>Đăng nhập</h2>
<label for="pw">Mật khẩu</label><div class="pf"><input id="pw" type="password" autocomplete="current-password" autofocus><button type="button" id="eye" aria-label="Hiện / ẩn mật khẩu"><svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor"><path id="ey" d="M12 4.5C7 4.5 2.7 7.6 1 12c1.7 4.4 6 7.5 11 7.5s9.3-3.1 11-7.5c-1.7-4.4-6-7.5-11-7.5zM12 17a5 5 0 110-10 5 5 0 010 10zm0-8a3 3 0 100 6 3 3 0 000-6z"/></svg></button></div>
<div id="er"></div><button id="go" type="button">Đăng nhập</button></div></div>'''%logo
js='''const ENC={s:"%s",i:"%s",c:"%s"};
const b64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
async function unlock(pw){const km=await crypto.subtle.importKey('raw',new TextEncoder().encode(pw),'PBKDF2',false,['deriveKey']),k=await crypto.subtle.deriveKey({name:'PBKDF2',salt:b64(ENC.s),iterations:200000,hash:'SHA-256'},km,{name:'AES-GCM',length:256},false,['decrypt']),p=await crypto.subtle.decrypt({name:'AES-GCM',iv:b64(ENC.i)},k,b64(ENC.c));return JSON.parse(await new Response(new Blob([p]).stream().pipeThrough(new DecompressionStream('gzip'))).text())}
const $l=s=>document.querySelector(s);let busy=0;
async function tryLogin(pw,auto){if(busy||!pw)return;busy=1;if(!auto){$l('#go').textContent='Đang kiểm tra…';$l('#er').textContent=''}
 try{const D=await unlock(pw);try{sessionStorage.setItem('af_k',pw)}catch(e){}$l('#lg').remove();$l('#app').style.display='block';boot(D)}
 catch(e){try{sessionStorage.removeItem('af_k')}catch(x){}if(!auto){$l('#er').textContent='Mật khẩu không đúng. Vui lòng thử lại.';$l('#go').textContent='Đăng nhập';const c=$l('#lcd');c.classList.remove('shk');void c.offsetWidth;c.classList.add('shk');$l('#pw').select()}}busy=0}
$l('#pw').oninput=e=>$l('#go').classList.toggle('on',!!e.target.value);
$l('#pw').onkeydown=e=>{if(e.key=='Enter')tryLogin(e.target.value)};$l('#go').onclick=()=>tryLogin($l('#pw').value);
$l('#eye').onclick=()=>{const p=$l('#pw');p.type=p.type=='password'?'text':'password';$l('#ey').style.opacity=p.type=='text'?.55:1};
try{const k=sessionStorage.getItem('af_k');if(k)tryLogin(k,1)}catch(e){}
'''%(S_,I_,C_)
# assemble
pre=h[:s0]
pre=pre.replace('</style>',css+'</style>',1).replace('<body><div class="w">','<body>'+html+'<div id="app" style="display:none"><div class="w">',1)
out=pre+'<script>\nfunction boot(D){'+body+'}\n'+js+'</script></div></body></html>'
open('dist/affina_dashboard.html','w').write(out)
print(len(out)//1024,'KB','Affina' in out[:0] , 'Hệ' )
