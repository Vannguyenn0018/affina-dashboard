"""Chỉ dựng lại trang (dist/index.html) từ src/template.html, GIỮ NGUYÊN gói dữ liệu đã mã hóa đang chạy.
Dùng khi chỉ sửa giao diện (vd thêm tab Thi đua) mà không cần build lại dữ liệu / mật khẩu.
Chạy: python src/build_shell.py [đường_dẫn_index.html_đang_chạy]   (mặc định dist/index.html)
Ra:   dist/index.html (+ dist/affina_dashboard.html). File d_<mã>.pack KHÔNG đổi: chỉ cần đưa index.html lên."""
import re,sys,json,shutil
cur=sys.argv[1] if len(sys.argv)>1 else 'dist/index.html'
old=open(cur,encoding='utf-8').read()
s0=old.index('<script>\nfunction boot(D){')
e0=old.index('}\nconst ITER=',s0)
tpl=open('src/template.html',encoding='utf-8').read().replace('/*TITLES*/{}',open('src/titles.json',encoding='utf-8').read(),1)
t0=tpl.index('<script>\nconst D=');body=tpl[t0+len('<script>\n'):tpl.index('</script></body>')]
body=body.replace('const D=/*DATA*/,dic=D.dic,','const dic=D.dic,',1);assert 'const dic=D.dic' in body
# phần đầu trang mới (CSS + HTML) + phần đăng nhập cũ (CSS/HTML đăng nhập, IDX, PACK) giữ nguyên
pre_old=old[:s0];pre_new=tpl[:t0]
lcss=pre_old[pre_old.index('\n#lg{'):pre_old.index('</style>')]
lhtml=pre_old[pre_old.index('<div id="lg">'):pre_old.index('<div id="app" style="display:none">')]
pre=pre_new.replace('</style>',lcss+'</style>',1).replace('<body><div class="w">','<body>'+lhtml+'<div id="app" style="display:none"><div class="w">',1)
tail=old[e0+2:]                                   # 'const ITER=...' tới hết (IDX, PACK, đăng nhập)
out=pre+'<script>\nfunction boot(D){'+body+'}\n'+tail
assert 'const IDX=' in out and 'function boot(D)' in out
open('dist/affina_dashboard.html','w',encoding='utf-8').write(out);shutil.copy('dist/affina_dashboard.html','dist/index.html')
print('index.html mới:',len(out)//1024,'KB · gói dữ liệu giữ nguyên:',re.search(r'PACK=("[^"]+")',out).group(1))
