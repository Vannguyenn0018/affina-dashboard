"""Gán Cấp 1/2/3 cho từng hợp đồng từ mgr_luc_ban.json + nhanvien.xlsx (theo affina_mapping.py).
Chạy: AFFINA_RAW=/duong/dan/Dashboard_Van_raw python src/map_contracts.py  ->  build/mapping_hopdong_cap123.csv
(s = người bán, d = quản lý trực tiếp, m = các cấp trên)"""
import json,sys,pandas as pd,collections as C
import os
from affina_mapping import retier,TIER_OF,TOP
R=os.environ.get('AFFINA_RAW','./Dashboard_Van_raw').rstrip('/')+'/'
M=json.load(open(R+'mgr_luc_ban.json'))
nv=pd.read_excel(R+'nhanvien.xlsx',dtype=str)
k9=lambda c: None if c is None or (isinstance(c,float)) or pd.isna(c) else (lambda s:(s[:-2] if s.endswith('.0') else s).lstrip('0'))(str(c).strip())
nv['k']=nv['Mã code sale'].map(k9); nv['qk']=nv['QL - Mã code'].map(k9)
T=nv[nv.k.notna()].drop_duplicates('k').set_index('k')
def lab(k):
    r=T.loc[k]; return f"{r['Họ tên']} (0{k})"
def title(k): return str(T.loc[k]['Chức danh']).upper() if k in T.index and pd.notna(T.loc[k]['Chức danh']) else None
def depth(s,x):  # khoảng cách x -> s trong cây hiện tại (để sắp gần->xa)
    cur=s;i=0;seen={s}
    while cur in T.index:
        cur=T.loc[cur]['qk']
        if not cur or cur in seen: break
        i+=1; seen.add(cur)
        if cur==x: return i
    return 99
rows=[]
for key,v in M.items():
    s=k9(v['s']); d=k9(v['d']) if v['d'] else None
    ms=[k9(x) for x in v['m']]
    ms=sorted(ms,key=lambda x:(depth(s,x),(TIER_OF.get(title(x) or '',9)),x))
    codes=[s]+([d] if d else [])+ms
    cands=[(lab(c) if c in T.index else None, title(c), 0) for c in codes]
    cands=[x for x in cands if x[0]]
    ch=T.loc[s]['Channel'] if s in T.index else 'Không rõ kênh'
    q3,q2,q1=retier(cands,f'{ch} – Chưa phân cấp')
    got=[t for t,q in ((3,q3),(2,q2),(1,q1))]
    virt=q3.endswith('Chưa phân cấp')
    rows.append((key,'0'+s if s else '',ch,q3,q2,q1,'Chưa có quản lý' if virt else 'Có quản lý'))
o=pd.DataFrame(rows,columns=['DB_ma_hop_dong_affina','Code sale','Channel NV','Cấp 1 · VCD/SBDD','Cấp 2 · BDD','Cấp 3 · BDM','Trạng thái gán'])
# gán bù hay đủ: đếm số cấp phân biệt
o['Số cấp khác nhau']=o[['Cấp 1 · VCD/SBDD','Cấp 2 · BDD','Cấp 3 · BDM']].nunique(axis=1)
o.drop(columns=['Số cấp khác nhau']).to_csv('build/mapping_hopdong_cap123.csv',index=False,encoding='utf-8-sig')
print(len(o),o['Trạng thái gán'].value_counts().to_dict())
