"""Cập nhật tăng dần: giữ nguyên số liệu đã xử lý (build/base_D.json, đến 30/11), thêm phần mới:
 1. Đơn online (mã sale số) từ payment JSON sau ngày chốt của base; ưu tiên dòng capdon nếu có (đủ sản phẩm).
 2. Kênh ABBank (mã sale 'E…') từ payment JSON, nhóm 'Đối tác – ABBank'; sản phẩm 'Chưa xác định'.
 3. Đơn chờ cấp: thay bằng chocap_raw (da_thanh_toan=1).
Chạy: python src/update_delta.py <thu_muc_Data_json> <thu_muc_raw> <nhanvien_phancap.xlsx>   -> build/data.js"""
import json,sys,glob,re,os,collections as C,datetime as dt
import pandas as pd
sys.path.insert(0,os.path.dirname(__file__))
from hr_map import HR,k9,canon
DATA,RAW,HRX_P=sys.argv[1],sys.argv[2],sys.argv[3]
WB=(sys.argv[4] if len(sys.argv)>4 else os.environ.get('AFFINA_CAPDON_NEW'))   # 'Danh sách cấp đơn Offline (PTI).xlsx' mới nhất (tuỳ chọn)
B=json.load(open('build/base_D.json'));dic=B['dic'];R=B['R'];A=B['A'];AN=B['an'];QT=B['qt'];CHG=B['chg']
BASE_CUT=B['asof']                                   # ngày chốt của số liệu gốc
HRX=HR(HRX_P)
from zoneinfo import ZoneInfo
CAP=(dt.datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).date()-dt.timedelta(days=1))     # ngày chốt tối đa = hôm qua (không lấy số dở dang của hôm nay)
g=lambda p:glob.glob(os.path.join(DATA,p))[0]
num=lambda s:float(str(s).replace(',','')) if s not in(None,'') else 0.0
pdate=lambda s:dt.datetime.strptime(s,'%B %d, %Y, %I:%M %p')
mi=lambda d:d.year*12+d.month-1
def e(k,v):
    if v in dic[k]:return dic[k].index(v)
    dic[k].append(v)
    if k in QT:QT[k].append({'q3':3,'q2':2,'q1':1}.get(k,0))
    return len(dic[k])-1
def ch_i(name,grp=None):
    i=e('ch',name)
    if grp:CHG[str(i)]=grp
    return i
UNK_SP=e('sp','(Chưa xác định)');UNK_NBH=e('nbh','(Chưa xác định)');LB_OTHER=e('lb','Khác')
# ---- tra đại lý theo tên (chỉ khi tên duy nhất) ----
nm=C.defaultdict(list)
for i,n in enumerate(AN):nm[canon(n)].append(i)
byn={k:v[0] for k,v in nm.items() if len(v)==1}
ag_code={}                                            # mã sale -> chỉ số đại lý (cả đại lý mới thêm)
def agent_of(code,first_ym):
    k=k9(code) if re.fullmatch(r'\d+',str(code or '')) else str(code).strip().upper()
    if k in ag_code:return ag_code[k]
    ai=None
    if re.fullmatch(r'\d+',str(code or '')):
        r=HRX.rows.get(k)
        if r is not None:ai=byn.get(canon(r['Họ tên']))
    if ai is None:ai=-1
    ag_code[k]=ai;return ai
HRCH={'AFFINA_Fieldman':'Fieldman','Core Agency':'Core Agency','Neo':'Neo','CTV_TSA (TSA 2)':'CTV_TSA (TSA 2)','TSA':'TSA'}
def tiers_num(code):
    t=HRX.tiers(code)
    return t if t else None
def ids3(t):return e('q3',t[0]),e('q2',t[1]),e('q1',t[2])
# ---- 0) Danh sách hợp đồng: ghép số HĐ / người được BH từ capdon vào từng dòng R gốc (theo ngày + phí + sản phẩm) ----
sv=lambda v:'' if v is None or (isinstance(v,float) and v!=v) or str(v).strip() in('nan','None') else str(v).strip()
cdall=pd.read_excel(os.path.join(RAW,'capdon.xlsx'),sheet_name='DS tổng',dtype=str)
cn=cdall.copy();cn.columns=[c.replace('\n',' ') for c in cn.columns]
cn=cn[cn['Ngày thanh toán']<=BASE_CUT].copy()
cn['hd']=cn['Số hợp đồng'].fillna(cn['DB_ma_hop_dong_affina']).fillna(cn['Ma_HD_Affina']).fillna('')
cn['nb']=cn['Tên Người được BH'].fillna('')
cn['phi']=pd.to_numeric(cn['Số tiền thanh toán'],errors='coerce').round()
cn['ym']=cn['Ngày thanh toán'].str[:4].astype(int)*12+cn['Ngày thanh toán'].str[5:7].astype(int)-1
cn['day']=cn['Ngày thanh toán'].str[8:10].astype(int)
gg=cn.groupby(['hd','nb','ym'],sort=False).agg(phi=('phi','sum'),day=('day','min'),sp=('Sản phẩm','first'),pt=('Đối tác nhà bảo hiểm','first'),lbr=('Loại bảo hiểm','first')).reset_index()
nz=lambda t:re.sub(r'\W+','',str(t).lower())
cand=C.defaultdict(list)
for _,x in gg.iterrows():cand[(int(x.ym),int(x.day),int(x.phi) if x.phi==x.phi else 0)].append((x.hd,x.nb,nz(x.sp),sv(x.sp),sv(x.pt),sv(x.lbr)))
KD=[None]*len(R);kmatch=0
SPV,NBV,LBV=(C.defaultdict(C.Counter) for _ in range(3))   # học quy đổi tên thô -> chỉ số dic từ các dòng đã ghép
for i,r in enumerate(R):
    if r[10]==1:continue
    L=cand.get((r[6],r[7],r[8]))
    if not L:continue
    j=next((j for j,c in enumerate(L) if c[2]==nz(dic['sp'][r[2]])),0)
    c=L.pop(j);KD[i]=[c[0],c[1]];kmatch+=1
    SPV[c[3]][r[2]]+=1;NBV[c[4]][r[13]]+=1;LBV[c[5]][r[1]]+=1
print('ghép số HĐ cho',kmatch,'/',sum(1 for r in R if r[10]!=1),'dòng gốc')
# ---- 1) bỏ đơn chờ cấp cũ; thay bằng chocap_raw ----
keep=[i for i,r in enumerate(R) if r[10]!=1];KD=[KD[i] for i in keep];R[:]=[R[i] for i in keep]
UNKR=[]      # (chỉ số dòng, mã/tên sale, tháng) của dòng chưa gắn được đại lý lúc nạp; gắn lại sau khi nạp xong danh sách tài khoản
_US=None
def add(row,k):
    global _US
    if _US and row[12]<0 and row[6]==_US[1] and (_US[2] is None or row[8]==_US[2]):UNKR.append((row,_US[0],_US[1]))
    _US=None
    R.append(row);KD.append(k if k and (k[0] or k[1]) else None)
LBMAP=lambda sp,nv:'BHYT/BHXH' if re.search(r'BHYT|BHXH',sp,re.I) else 'Xe máy' if re.search(r'XE (MOTO|ĐIỆN)',sp,re.I) else 'Ô tô' if re.search(r'Ô TÔ|OTO',sp,re.I) else {'Sức Khỏe':'Sức khỏe','Tài Sản':'Tài sản','Xe ô tô':'Ô tô'}.get(nv,'Khác')
SPMAP=lambda sp,prog:('Affina Care' if re.search(r'AFFINA CARE',prog,re.I) else 'Affina 100' if re.search(r'AFFINA 100',prog,re.I) else 'MIC Care' if re.search(r'MIC CARE',prog,re.I) else 'TNDS ô tô' if re.search(r'TNDS BẮT BUỘC',prog,re.I) else 'BHYT hộ gia đình' if re.search(r'BHYTHGD',sp) else 'BHXH tự nguyện' if re.search(r'BHXH',sp) else 'Affina_Sống_Khỏe' if re.search(r'Sống Khỏe',prog,re.I) else sp.strip())
NBHMAP={'TCGIns':'TCGI','PVI DIGITAL':'PVI','TASCO':'Tasco','BMIBN':'Bảo Minh'}
ck=pd.read_excel(os.path.join(RAW,'chocap_raw.xlsx'),dtype=str);ck=ck[ck.da_thanh_toan=='1']
nck=0
for _,x in ck.iterrows():
    d=dt.datetime.strptime(x.Ngay_tao[:19],'%Y-%m-%d %H:%M:%S');code=x.Ma_sale
    t=tiers_num(code)
    ai=agent_of(code,mi(d));ch=A[ai][0] if ai>=0 else e('ch','H.O — chưa phân loại')
    if t is None:q=(A[ai][3],A[ai][4],A[ai][5]) if ai>=0 else (e('q3','(Chưa gán)'),e('q2','(Chưa gán)'),e('q1','(Chưa gán)'))
    else:q=ids3(t)
    sp=SPMAP(x.ten_san_pham,str(x.Ten_Chuong_trinh));spi=dic['sp'].index(sp) if sp in dic['sp'] else e('sp',sp)
    lb=LBMAP(x.ten_san_pham,x.Nghiep_vu);lbi=e('lb',lb)
    nb=NBHMAP.get(x.ten_NBH,x.ten_NBH);nbi=dic['nbh'].index(nb) if nb in dic['nbh'] else UNK_NBH
    tt=1 if re.search(r'TÁI TỤC|TT$|RENEW',str(x.Ten_Chuong_trinh),re.I) else 0
    add([ch,lbi,spi,q[0],q[1],q[2],mi(d),d.day,round(float(x.Phi_don_co_VAT)),1,1,tt,ai,nbi,1],[sv(x.ma_hop_dong_affina),sv(x.ten_NDBH_chinh)]);nck+=1
# ---- 2) payment JSON ----
P=json.load(open(g('payment*')))
cd=pd.read_excel(os.path.join(RAW,'capdon.xlsx'),sheet_name='DS tổng',dtype=str)
cd=cd[cd['Ngày thanh toán']>BASE_CUT]
cd_ids=set(cd.DB_ma_hop_dong_affina.dropna())|set(cd.Ma_HD_Affina.dropna())
renew_ids={x['Ma HD tai tuc'] for x in json.load(open(g('renewal*'))) if x['Ma HD tai tuc']}|{x['Ma HD tai tuc'] for x in json.load(open(g('danh_sach*')))}
S={}
for s in json.load(open(g('sales*'))):S.setdefault((s['Ma nhan vien'] or '').strip().upper(),s)
# Điều chỉnh chức danh theo xác nhận của người dùng (chưa có trong Excel phân cấp): mã -> chức danh ghi đè
TITLE_OVR={'0396527686':'VCD','0982753236':'BDD','0394937849':'BDD'}          # Nguyễn Trọng Hiếu: VCD mới (kênh Neo); sales_agent đang ghi 'SD'; Huỳnh Ngọc Viễn 0982753236 = BDD (xác nhận 16/12; sales_agent ghi 'SM'); Phan Huỳnh Thanh Trúc 0394937849 = BDD (nhân sự mới, thư mời 17/12; sales_agent ghi 'SM', kênh Neo, QL Nguyễn Trọng Hiếu 0396527686)
for c_,t_ in TITLE_OVR.items():
    if c_ in S:S[c_]['Chuc danh / cap bac']=t_
nfix=C.Counter()
# 2a0) file cấp đơn mới nhất (nhiều sheet theo nghiệp vụ): các đơn thanh toán sau ngày chốt của số liệu gốc
wb_hd=set()
if WB:
    import warnings;warnings.filterwarnings('ignore')
    best=lambda V:V.most_common(1)[0][0] if V else None
    mp=lambda V,raw,dflt:(best(V[raw]) if V.get(raw) else dflt)
    def rd(sh,h):
        df=pd.read_excel(WB,sheet_name=sh,header=h,dtype=object);df.columns=[re.sub(r'\s+',' ',str(c)).strip() for c in df.columns];return df
    def cl(df,*ns):
        for n in ns:
            if n in df.columns:return n
    SPEC=[('Sức khỏe',2,'BHSK',dict(d=['Ngày thanh toán'],hd=['Số hợp đồng','Số GCNBH'],nb=['Thông tin Người được bảo hiểm'],phi=['Số tiền thanh toán','Phí bảo hiểm'],sale=['Code sale.1','Code sale'],ptn=['Nhà bảo hiểm'],sp=['Sản phẩm'])),
          ('Du lịch',0,'BHDL',dict(d=['Ngày thanh toán'],hd=['Số hợp đồng'],nb=['Họ Và Tên'],phi=['Phí bảo hiểm'],sale=['Tên sale'],ptn=['Đối tác nhà BH'],sp=['Sản phẩm'])),
          ('Bao hiem oto',0,'BHOTO',dict(d=['Ngày thanh toán'],hd=['Số GCN'],nb=['Tên khách hàng'],phi=['Số tiền'],sale=['Code sale'],ptn=['Đối tác nhà bảo hiểm'],sp=['Sản phẩm'])),
          ('BHYTBHXH',1,'BHYT/BHXH',dict(d=['Ngày thanh toán'],hd=['Mã tờ khai','Mã BHXH'],nb=['Họ tên NĐBH'],phi=['Phí Bảo hiểm'],sale=['Code sales'],ptn=['Đối tác NBH'],sp=['Sản phẩm'])),
          ('Thông tin cấp Bảo hiểm xe máy',1,'BHXM',dict(d=['NGÀY CẤP ĐƠN'],hd=['Số hợp đồng'],nb=['TÊN KHÁCH HÀNG'],phi=['TỔNG PHÍ BẢO HIỂM'],sale=['Code sale'],ptn=['Đối tác nhà bảo hiểm'],sp=['Sản phẩm']))]
    pay_hd={(sv(p['So HD nha BH'])) for p in json.load(open(g('payment*'))) if p['TT thanh toan']=='Thành công'}
    grp={};late=C.Counter();unk_sp=C.Counter()
    PMX=max(pdate(p['Ngay thanh toan']) for p in P if p['TT thanh toan']=='Thành công' and pdate(p['Ngay thanh toan']).date()<=CAP).strftime('%Y-%m-%d');held=0
    for sh,h,lbr,m in SPEC:
        df=rd(sh,h);cc_={k:cl(df,*v) for k,v in m.items()}
        dts=pd.to_datetime(df[cc_['d']],errors='coerce')
        for ix in range(len(df)):
            d=dts.iloc[ix]
            if pd.isna(d):continue
            r=df.iloc[ix]
            if d.strftime('%Y-%m-%d')<=BASE_CUT:
                continue
            if d.strftime('%Y-%m-%d')>PMX:held+=1;continue          # giữ ngày chốt thống nhất với dữ liệu online
            get=lambda k:sv(r[cc_[k]]) if cc_.get(k) else ''
            hd=get('hd');nb=get('nb');sale=get('sale');sp=get('sp');ptn=get('ptn')
            try:phi=round(float(str(r[cc_['phi']]).replace(',','')))
            except Exception:phi=0
            if sh=='Thông tin cấp Bảo hiểm xe máy' and not hd and 'MOTO' in sp.upper():   # dòng xe máy bị lệch cột
                hd=sp;sp='';sale=sv(r.get('LOẠI XE')) if re.fullmatch(r'\d+',sv(r.get('LOẠI XE'))) else sale
            if 'Ngày hoàn phí' in df.columns and sv(r.get('Ngày hoàn phí')):continue
            if phi<=0 or not hd:continue
            k=(hd,nb,mi(d.to_pydatetime()));
            if k in grp:grp[k]['phi']+=phi;grp[k]['day']=min(grp[k]['day'],d.day)
            else:grp[k]=dict(hd=hd,nb=nb,phi=phi,day=d.day,ym=mi(d.to_pydatetime()),sale=sale,sp=sp,ptn=ptn,lbr=lbr,sh=sh)
    nwb=0;nwb_on=0
    for k,x in grp.items():
        sale=x['sale'];ai=-1;t=None
        if re.fullmatch(r'\d{8,11}',sale):t=tiers_num(sale);ai=agent_of(sale,x['ym'])
        elif sale and canon(sale) in byn:ai=byn[canon(sale)]
        _US=(sale,x['ym'],x['phi']) if ai<0 else None
        chn=A[ai][0] if ai>=0 else e('ch','H.O — chưa phân loại')
        q=ids3(t) if t else ((A[ai][3],A[ai][4],A[ai][5]) if ai>=0 else (e('q3','(Chưa gán)'),e('q2','(Chưa gán)'),e('q1','(Chưa gán)')))
        spi=mp(SPV,x['sp'],None)
        if spi is None and x['sp'].lower().startswith('bảo hiểm du lịch'):spi=dic['sp'].index('Bảo hiểm du lịch')
        if spi is None:spi=dic['sp'].index(x['sp']) if x['sp'] in dic['sp'] else UNK_SP;unk_sp[x['sp']]+=1 if spi==UNK_SP else 0
        lbi=mp(LBV,x['lbr'],LB_OTHER);nbi=mp(NBV,x['ptn'],UNK_NBH)
        on=1 if x['hd'] in pay_hd else 0
        add([chn,lbi,spi,q[0],q[1],q[2],x['ym'],x['day'],x['phi'],on,0,1 if re.search(r'renew|tái tục',x['sp'],re.I) else 0,ai,nbi,1],[x['hd'],x['nb']]);nwb+=1;nwb_on+=on;wb_hd.add(x['hd']);nfix['workbook_'+('online' if on else 'offline')]+=1
    print('dòng cấp đơn sau ngày chốt',PMX,'(chưa hiển thị):',held);print('file cấp đơn mới:',nwb,'hợp đồng sau',BASE_CUT,'(online',nwb_on,'/ offline',nwb-nwb_on,') | sản phẩm chưa quy đổi được:',dict((k,v) for k,v in unk_sp.items() if v))
# 2a) dòng capdon sau ngày chốt (đủ sản phẩm / loại BH / nhà BH)
LBC={'BHSK':'Sức khỏe','Sức Khỏe':'Sức khỏe','BHXM':'Xe máy','BHYT/BHXH':'BHYT/BHXH','BHOTO':'Ô tô','SME':'Khác'}
for _,x in cd.iterrows():
    if x['Nguồn cấp đơn']=='Chỉ Capdon' and not x['Số tiền thanh toán']:continue
    if WB and (sv(x['Số hợp đồng']) or sv(x['DB_ma_hop_dong_affina'])) in wb_hd:continue
    d=dt.datetime.strptime(x['Ngày thanh toán'][:10],'%Y-%m-%d');code=x['Code sale']
    t=tiers_num(code);ai=agent_of(code,mi(d)) if re.fullmatch(r'\d+',str(code or '')) else -1
    if ai<0 and x['Tên sale'] and canon(x['Tên sale']) in byn:ai=byn[canon(x['Tên sale'])]
    _US=(str(code or '').strip() or sv(x['Tên sale']),mi(d),None) if ai<0 else None
    chn=A[ai][0] if ai>=0 else e('ch','H.O — chưa phân loại')
    q=ids3(t) if t else ((A[ai][3],A[ai][4],A[ai][5]) if ai>=0 else (e('q3','(Chưa gán)'),e('q2','(Chưa gán)'),e('q1','(Chưa gán)')))
    sp=str(x['Sản phẩm']);spi=dic['sp'].index(sp) if sp in dic['sp'] else UNK_SP
    lbi=e('lb',LBC.get(x['Loại bảo hiểm'],'Khác'));nb=NBHMAP.get(x['Đối tác nhà bảo hiểm'],x['Đối tác nhà bảo hiểm']);nbi=dic['nbh'].index(nb) if nb in dic['nbh'] else UNK_NBH
    on=1 if x['Nguồn cấp đơn'] in('Cả 2','Chỉ DB') else 0
    add([chn,lbi,spi,q[0],q[1],q[2],mi(d),d.day,round(float(x['Số tiền thanh toán'])),on,0,1 if x['Là đơn tái tục'] else 0,ai,nbi,1],[sv(x['Số hợp đồng']) or sv(x['DB_ma_hop_dong_affina']),sv(x[[c for c in cd.columns if c.startswith('Tên Người')][0]])]);nfix['capdon']+=1
# 2b) payment thành công chưa có trong capdon
ABB=ch_i('ABBank','Đối tác – ABBank')
AB_Q3=e('q3','ABBank – Chưa phân cấp')
first={}
# (16/12) Sản phẩm cho đơn 'không kênh – source 2' (ABBank): bảng doanh số theo kênh×sản phẩm cho thấy kênh này chỉ bán 2 sản phẩm của OPES:
#   An Bình Phát Lộc (26.782 HĐ, TB ~1,39tr) và Bảo hiểm sức khỏe người vay vốn (384 HĐ, TB ~15,8tr) -> tách theo mức phí (>10tr = người vay vốn). SUY LUẬN theo mức phí.
_CTF=glob.glob(os.path.join(DATA,'contract*'))
_CJ={x['Ma HD Affina']:x for x in json.load(open(_CTF[0]))} if _CTF else {}
SP_PL=e('sp','An Bình Phát Lộc (OPES)');SP_VV=e('sp','Bảo hiểm khoản vay – người vay vốn (OPES)');LB_VV=e('lb','Bảo hiểm khoản vay');NBH_OPES=e('nbh','OPES')
def _abprod(mid):
    x=_CJ.get(mid)
    if not x or x.get('Channel ID') or str(x.get('Source')) not in('2','6'):return None
    if str(x.get('Source'))=='6':return (SP_PL,0,NBH_OPES)      # source 6: bảng doanh số ghi 100% An Bình Phát Lộc (1.713 HĐ)
    return (SP_VV,LB_VV,NBH_OPES) if num(x['Phi goc'])>10_000_000 else (SP_PL,0,NBH_OPES)
_nab=0

for p in P:
    if p['TT thanh toan']!='Thành công' or p['Ma trang thai HD'] in('-1','19'):continue   # 19 = Cấp đơn lỗi: không tính doanh thu (quyết định 21/12/2026)
    d=pdate(p['Ngay thanh toan']);code=(p['Ma sale'] or '').strip()
    if d.date()>CAP:continue
    isE=not re.fullmatch(r'\d+',code)
    if not isE and d.strftime('%Y-%m-%d')<=BASE_CUT:continue          # kênh cũ: giữ số base đến ngày chốt
    if p['Ma HD Affina'] in cd_ids or sv(p['So HD nha BH']) in wb_hd:continue
    phi=round(num(p['So tien']))
    if phi<=0:continue
    tt=1 if p['Ma HD Affina'] in renew_ids else 0
    if isE:
        k=code.upper();s=S.get(k)
        kenh=(s['Kenh'] if s else 'ABBank – không rõ').strip();br=kenh.split(' / ')[0].strip() or 'ABBank';
        q2=e('q2',br);q1=e('q1',kenh)
        if k not in ag_code:
            A.append([ABB,-1,-1,AB_Q3,q2,q1,0,0,0,0]);AN.append(canon(s['Ho ten']) if s else k);ag_code[k]=len(A)-1   # nhân viên ngân hàng: không tính là đại lý Affina (không vào Inforce / Tuyển mới / Active của MAPA)
        ai=ag_code[k]
        _pr=_abprod(p['Ma HD Affina']);_nab+=bool(_pr);add([ABB,_pr[1] if _pr else LB_OTHER,_pr[0] if _pr else UNK_SP,A[ai][3],A[ai][4],A[ai][5],mi(d),d.day,phi,1,0,tt,ai,_pr[2] if _pr else UNK_NBH,1],[sv(p['So HD nha BH']) or p['Ma HD Affina'],'']);nfix['abbank']+=1
    else:
        t=tiers_num(code);ai=agent_of(code,mi(d))
        if ai<0:
            r=HRX.rows.get(k9(code));nm_=canon(r['Họ tên']) if r is not None else code
            chn=e('ch',HRCH.get(str(r['Channel']) if r is not None else '','H.O — chưa phân loại'))
            q=ids3(t) if t else (e('q3','(Chưa gán)'),e('q2','(Chưa gán)'),e('q1','(Chưa gán)'))
            A.append([chn,-1,-1,q[0],q[1],q[2],0,mi(d),0,1]);AN.append(nm_);ai=len(A)-1;ag_code[k9(code)]=ai;nfix['agent_moi']+=1
        chn=A[ai][0];q=ids3(t) if t else (A[ai][3],A[ai][4],A[ai][5])
        _pr=_abprod(p['Ma HD Affina']);_nab+=bool(_pr);add([chn,_pr[1] if _pr else LB_OTHER,_pr[0] if _pr else UNK_SP,q[0],q[1],q[2],mi(d),d.day,phi,1,0,tt,ai,_pr[2] if _pr else UNK_NBH,1],[sv(p['So HD nha BH']) or p['Ma HD Affina'],'']);nfix['online_so']+=1
print('đơn ABBank/không kênh gán sản phẩm theo mức phí (An Bình Phát Lộc / người vay vốn):',_nab)
# 2d) Nhân sự Affina (sales_agent): cập nhật tháng tạo tài khoản = tuyển mới, thêm nhân sự mới chưa có trong danh sách
ROLE={'Người bán':0,'Cấp 3 · BDM':1,'Cấp 2 · BDD':2,'Cấp 1 · VCD/SBDD':3,'Ban điều hành':3}
TITLE_TIER={'VCD':3,'CD':3,'CẤP 1':3,'GDPTKD - HOBD':3,'HEAD':3,'BDD':2,'CẤP 2':2,'GĐKD CC':2,'MANAGER':2,'SD':2,'BDM':1,'QLKD':1,'QUẢN LÝ':1,'SM':1,'TEAMLEAD':1}   # theo Excel phân cấp: Chức danh -> Cấp 1 (3) / Cấp 2 BDD (2) / Cấp 3 BDM (1) / người bán (0)
def tier_title(t):return TITLE_TIER.get(re.sub(r'\s+',' ',(t or '').strip()).upper(),0)
# Kênh theo sales_agent ('Kenh') khi tài khoản chưa có trong Excel phân cấp; đã kiểm chứng với nhân sự cũ: 'Kênh AFFINA mới' -> Core Agency 2.086/2.100, Neo 596/597, TSA mới -> CTV_TSA/TSA, Fieldman 208/208; để trống -> Core Agency (mặc định lịch sử)
KENH2CH={'Kênh AFFINA mới':'Core Agency','Kênh Affina_Neo mới':'Neo','Kênh AFFINA TSA mới':'CTV_TSA (TSA 2)','Kênh AFFINA_Fieldman':'Fieldman'}
kenh_ch=lambda s_:KENH2CH.get(sv(s_.get('Kenh')),'Core Agency')
def resolve(code,depth=0):                  # (Cấp 1, Cấp 2, Cấp 3) của một mã: ưu tiên Excel phân cấp; nếu chưa có thì dựng từ chức danh + quản lý trực tiếp trong sales_agent
    c=sv(code)
    if not c or depth>6:return None
    t=tiers_num(c) if re.fullmatch(r'\d+',c) else None
    if t:return t
    s_=S.get(c.upper())
    if not s_:return None
    ti=sv(s_.get('Chuc danh / cap bac'));rl=tier_title(ti);lb=canon(s_['Ho ten'])+(' ('+ti+')' if ti else '')
    if rl==3:return (lb,lb,lb)
    m=resolve(s_.get('Quan ly truc tiep'),depth+1)
    if not m:return None
    return (m[0],lb,lb) if rl==2 else (m[0],m[1],lb) if rl==1 else m
tiers_chain=resolve
UNKCH=e('ch','H.O — chưa phân loại');UNKQ3=e('q3','(Chưa gán)');RECL={}
rec=C.Counter();fixm=0;addn=0;same=0;chg_ex=C.Counter()
for s_ in S.values():
    if s_.get('Nguon')!='Affina':continue
    try:d=pdate(s_['Ngay tao TK'])
    except Exception:continue
    ym=mi(d)
    if ym<24321 or d.date()>CAP:continue                      # chỉ rà 3 tháng gần nhất (từ 10/2026)
    code=sv(s_['Ma nhan vien']);kk=k9(code) if re.fullmatch(r'\d+',code) else code.upper()
    ai=ag_code.get(kk,None)
    if ai is None:ai=agent_of(code,ym) if re.fullmatch(r'\d+',code) else -1
    if ai<0 and canon(s_['Ho ten']) in byn:ai=byn[canon(s_['Ho ten'])]
    if ai>=0:
        if A[ai][7]!=ym:chg_ex[(A[ai][7],ym)]+=1;A[ai][7]=ym;fixm+=1
        else:same+=1
        if tier_title(sv(s_.get('Chuc danh / cap bac')))>A[ai][6]:A[ai][6]=tier_title(sv(s_.get('Chuc danh / cap bac')))
        if A[ai][0]==UNKCH or A[ai][3]==UNKQ3:                 # đại lý chưa phân loại: bổ sung kênh / cấp từ sales_agent
            if A[ai][0]==UNKCH:A[ai][0]=e('ch',kenh_ch(s_))
            if A[ai][3]==UNKQ3:
                t_=resolve(code)
                if t_:A[ai][3],A[ai][4],A[ai][5]=ids3(t_)
            RECL[ai]=tuple(A[ai][:6])
        rec[(ym,A[ai][6])]+=1;continue
    cn_=nm.get(canon(s_['Ho ten']),[])
    if cn_:                                                   # trùng tên: coi là khớp nếu một người cùng tên đã có tháng tạo đúng
        hit=[c for c in cn_ if A[c][7]==ym]
        if hit:rec[(ym,A[hit[0]][6])]+=1;same+=1;continue
    hr_r=HRX.rows.get(k9(code)) if re.fullmatch(r'\d+',code) else None
    tr=ROLE.get(str(hr_r['Vai trò chuẩn hóa']),0) if hr_r is not None else tier_title(s_.get('Chuc danh / cap bac'))
    t=tiers_num(code) if hr_r is not None else None
    if t is None:t=resolve(code)
    q=ids3(t) if t else (e('q3','(Chưa gán)'),e('q2','(Chưa gán)'),e('q1','(Chưa gán)'))
    chn=e('ch',HRCH.get(str(hr_r['Channel']),'H.O — chưa phân loại')) if hr_r is not None else e('ch',kenh_ch(s_))
    A.append([chn,-1,-1,q[0],q[1],q[2],tr,ym,0,1]);AN.append(canon(s_['Ho ten']));ag_code[kk]=len(A)-1;addn+=1;rec[(ym,tr)]+=1
for r_ in R:                                                  # lan sang các dòng đơn của những đại lý vừa được phân loại lại
    a_=RECL.get(r_[12])
    if a_:
        if r_[0]==UNKCH:r_[0]=a_[0]
        if r_[3]==UNKQ3:r_[3],r_[4],r_[5]=a_[3],a_[4],a_[5]
print('đại lý chưa phân loại được bổ sung kênh/cấp từ sales_agent:',len(RECL))
print('nhân sự Affina tạo mới 10–12/2026:',dict(sorted(((k[0]%12+1,k[1]),v) for k,v in rec.items())),'| sửa tháng tạo:',fixm,'| thêm mới:',addn,'| đã khớp sẵn:',same)
# 2c) hợp đồng Offline trong hệ thống (file contract): đơn offline sau ngày chốt gốc chưa có trong số liệu
CT=glob.glob(os.path.join(DATA,'contract*'))
if CT:
    nz=lambda t:re.sub(r'[\s‐‑–\-/_.]+','',str(t)).upper()
    have={nz(k[0]) for k in KD if k};nct=0;nct_skip=0;ct_old=0
    for x in json.load(open(CT[0])):
        if x['Loai HD']!='Offline' or x['Trang thai'] in('Hủy',):continue
        try:d=pdate(x['Ngay phat hanh (cap GCN)'] or x['Ngay tao'])
        except Exception:continue
        hd=sv(x['So HD nha BH'])
        if nz(hd) in have:continue
        if d.strftime('%Y-%m-%d')<=BASE_CUT:ct_old+=1       # đơn Offline cũ có trong file hợp đồng nhưng thiếu trong số liệu gốc: vẫn bổ sung đúng tháng phát hành
        if d.date()>CAP:nct_skip+=1;continue
        phi=round(num(x['Phi phai thu']))
        if phi<=0:continue
        code=sv(x['Ma sale']);t=tiers_num(code) if re.fullmatch(r'\d+',code) else None;ai=agent_of(code,mi(d)) if re.fullmatch(r'\d+',code) else -1
        _US=(code,mi(d),phi) if ai<0 else None
        chn=A[ai][0] if ai>=0 else e('ch','H.O — chưa phân loại')
        q=ids3(t) if t else ((A[ai][3],A[ai][4],A[ai][5]) if ai>=0 else (e('q3','(Chưa gán)'),e('q2','(Chưa gán)'),e('q1','(Chưa gán)')))
        add([chn,LB_OTHER,UNK_SP,q[0],q[1],q[2],mi(d),d.day,phi,0,0,1 if x.get('Tai tuc (1=co)')=='1' else 0,ai,UNK_NBH,1],[hd,'']);have.add(nz(hd));nct+=1;nfix['hd_offline_he_thong']+=1
    print('hợp đồng Offline trong hệ thống: thêm',nct,'| trong đó đơn cũ (≤'+BASE_CUT+') bổ sung vào đúng tháng cũ:',ct_old,'| sau ngày chốt:',nct_skip)
mx=max(pdate(p['Ngay thanh toan']) for p in P if p['TT thanh toan']=='Thành công' and pdate(p['Ngay thanh toan']).date()<=CAP)
WBMX=max([dt.datetime(r_[6]//12,r_[6]%12+1,r_[7]) for r_ in R if r_[9]==0 and r_[10]==0 and r_[6]>=24323]+[dt.datetime(2026,12,2)])
# 2e) Hết active = quá INACTIVE_DAYS ngày (mặc định 90 = 3 tháng) không đăng nhập. Ký hay chưa ký HĐ vẫn tính là nhân sự (tuyển mới) vì vẫn bán được.
#     Mốc: cột 'Dang nhap gan nhat' của sales_agent (chưa từng đăng nhập thì lấy ngày tạo tài khoản). Còn active tại cuối tháng X nếu hạn (đăng nhập cuối + 90 ngày) > cuối tháng X;
#     với tháng hiện tại dùng ngày chốt thay cho cuối tháng. Chỉ có ngày đăng nhập CUỐI nên các khoảng nghỉ giữa chừng trong quá khứ (rồi quay lại) không được tính.
INACTIVE_DAYS=int(os.environ.get('AFFINA_INACTIVE_DAYS','90'))
ASOF_END=dt.datetime.combine(mx.date(),dt.time(23,59,59))
_nv=pd.read_excel(os.path.join(RAW,'nhanvien.xlsx'),dtype=str)
CODE_AT={}                                              # chỉ số trong A -> mã nhân viên (A gốc cùng thứ tự với nhanvien.xlsx)
for i_,c_ in enumerate(_nv['Mã code sale']):
    if i_<len(A):CODE_AT[i_]=k9(c_) if re.fullmatch(r'\d+',str(c_)) else str(c_).strip().upper()
for k_,i_ in ag_code.items():
    if i_>=len(_nv) and A[i_][7]:CODE_AT[i_]=k_
LL={}
for s_ in S.values():
    if s_.get('Nguon')!='Affina':continue
    k_=k9(sv(s_['Ma nhan vien'])) if re.fullmatch(r'\d+',sv(s_['Ma nhan vien'])) else sv(s_['Ma nhan vien']).upper()
    d_=None
    for col in('Dang nhap gan nhat','Ngay tao TK'):
        try:d_=pdate(s_[col]);break
        except Exception:pass
    if d_:LL[k_]=d_
# Quy tắc mới (15/12, theo ban lãnh đạo): Inforce = số tài khoản CÒN HOẠT ĐỘNG = chưa bị khóa / nghỉ việc / xóa / từ chối (ký hay chưa ký vẫn tính, không xét đăng nhập).
#   Trạng thái lấy từ sales_agent; tháng kết thúc của tài khoản bị khóa/xóa = tháng đăng nhập cuối (không có thì tháng tạo) vì file không có ngày khóa.
#   Nhân sự nghỉ việc theo Excel phân cấp / dữ liệu gốc vẫn giữ nguyên trạng thái nghỉ.
BAD_TEXT=('Bị khóa',);BAD_MA=('7','5','-2')           # khóa / đã xóa (7) / từ chối (5) / hủy (-2)
nat=C.Counter();BADK=set()
for s_ in S.values():
    if s_.get('Nguon')!='Affina':continue
    cc_=sv(s_['Ma nhan vien']);k_=k9(cc_) if re.fullmatch(r'\d+',cc_) else cc_.upper()
    if sv(s_.get('Trang thai')) in BAD_TEXT or sv(s_.get('Ma trang thai')) in BAD_MA:BADK.add(k_)
for i_,k_ in CODE_AT.items():
    if not A[i_][7]:continue
    if k_ in BADK:
        d_=LL.get(k_)
        if A[i_][9] or not A[i_][8]:
            end_=max(mi(d_)-1 if d_ else A[i_][7],A[i_][7]) if d_ is not None else A[i_][7]
            A[i_][8]=min(end_,mi(ASOF_END)-1) if end_>=A[i_][7] else A[i_][7];A[i_][9]=0
        nat['bị khóa/xóa/từ chối → hết inforce']+=1
    else:nat['còn hoạt động / giữ nguyên trạng thái']+=1
print('quy tắc inforce = chưa khóa/nghỉ:',dict(nat))
# (16/12) Nhân sự đã nghỉ theo dữ liệu gốc: tháng nghỉ = THÁNG ĐĂNG NHẬP CUỐI (hết inforce từ cuối tháng trước đó) — cùng quy ước với tài khoản bị khóa ở trên,
#   để người có lần đăng nhập cuối trong tháng T không bị tính 'chấm dứt' ở tháng T+1.
nshift=0
for i_,k_ in CODE_AT.items():
    a_=A[i_]
    if a_[9] or not a_[8] or k_ in BADK:continue
    d_=LL.get(k_)
    if d_ is not None and a_[8]==mi(d_) and a_[8]>a_[7]:a_[8]-=1;nshift+=1
print('lùi tháng nghỉ về tháng đăng nhập cuối (quy ước thống nhất):',nshift)
# (16/12) Mã 'đơn vị ảo' Ban điều hành trong Excel phân cấp (CEO Phạm Trường Khánh – Core Agency, 'Chờ ký'): không phải nhân sự bán hàng, không tính vào VCD/Inforce của Neo
# (16/12) Ngày tạo/bắt đầu của từng nhân sự -> A[i][11] (chỉ khi cùng tháng với A[i][7]) để tab 'Nhịp theo ngày' vẽ tuyển mới theo ngày
_sd={}
try:
    import openpyxl as _ox
    for r_ in _ox.load_workbook(HRX_P,read_only=True)['Dữ liệu phân cấp'].iter_rows(min_row=2,values_only=True):
        if r_ and r_[0] and isinstance(r_[5],dt.datetime):_sd[k9(str(r_[0]).strip())]=r_[5]
except Exception as e_:print('không đọc được ngày bắt đầu từ Excel:',e_)
for s_ in S.values():
    if s_.get('Nguon')!='Affina' or not re.fullmatch(r'\d+',sv(s_['Ma nhan vien'])):continue
    try:_sd[k9(sv(s_['Ma nhan vien']))]=pdate(s_['Ngay tao TK'])
    except Exception:pass
nday=0
for i_,a_ in enumerate(A):
    while len(a_)<12:a_.append([] if len(a_)==10 else 0)
    k_=CODE_AT.get(i_);d_=_sd.get(k_) if k_ else None
    a_[11]=d_.day if d_ and a_[7] and mi(d_)==a_[7] else 0
    if a_[11]:nday+=1
print('nhân sự có ngày bắt đầu (cho lịch nhiệt tuyển mới):',nday,'/',sum(1 for a_ in A if a_[7]))
GHOST_CODES={k9(c_) for c_ in ['0384969855']}
for i_,k_ in CODE_AT.items():
    if k_ in GHOST_CODES:A[i_][7]=0;A[i_][8]=0;A[i_][9]=0;print('loại khỏi nhân sự (đơn vị ảo):',i_,AN[i_])
# --- Active theo ĐĂNG NHẬP: file 'theo_nhan_su ... ngay' (mã NV, ngày, số lần) -> mỗi đại lý có danh sách [tháng, ngày đăng nhập đầu tiên trong tháng,...] (A[i][10]);
#     từ 01/2026 trở đi; trước đó dashboard dùng lại cách cũ (có đơn). Đối chiếu với file 'theo_nhan_su ... thang'.
_fl=glob.glob(os.path.join(DATA,'*theo_nhan_su*ngay*.json'))
LGN={}
if _fl:
    _first={}
    _inv={k:i for i,k in CODE_AT.items()}
    for k_,i_ in ag_code.items():_inv.setdefault(k_,i_)
    _miss=C.Counter();_cnt=0
    for r_ in json.load(open(_fl[0])):
        c_=sv(r_['Ma nhan vien']);k_=k9(c_) if re.fullmatch(r'\d+',c_) else c_.upper()
        if int(r_['So lan dang nhap'] or 0)<=0:continue
        d_=dt.datetime.strptime(r_['Ngay'].strip(),'%B %d, %Y');ai_=_inv.get(k_)
        if ai_ is None:_miss[k_]+=1;continue
        ym_=d_.year*12+d_.month-1;key_=(ai_,ym_)
        if key_ not in _first or d_.day<_first[key_]:_first[key_]=d_.day
        _cnt+=1
    for a_ in A:
        if len(a_)<11:a_.append([])
        else:a_[10]=[]
    for (ai_,ym_),d_ in sorted(_first.items()):A[ai_][10]+= [ym_,d_]
    print('đăng nhập theo ngày: %d dòng gắn được vào đại lý, %d mã không khớp danh sách (%d lượt)'%(_cnt,len(_miss),sum(_miss.values())))
    _tf=glob.glob(os.path.join(DATA,'*theo_nhan_su*thang*.json'))
    if _tf:
        _m2=C.Counter();_m1=C.Counter()
        for (ai_,ym_) in _first:_m1[ym_]+=1
        for r_ in json.load(open(_tf[0])):
            y_,mo_=r_['Thang'].split('-');c_=sv(r_['Ma nhan vien']);k_=k9(c_) if re.fullmatch(r'\d+',c_) else c_.upper()
            if int(r_['So lan dang nhap'] or 0)>0 and k_ in _inv:_m2[int(y_)*12+int(mo_)-1]+=1
        print('đối chiếu số người đăng nhập theo tháng (ngày vs tháng):',[(k_-24312+1,_m1[k_],_m2[k_]) for k_ in sorted(_m1)])
    # (không đặt B['lg0']: Active quay về định nghĩa 'bán ≥1 HĐ trong tháng'; dữ liệu đăng nhập vẫn lưu ở A[i][10] để dùng khi cần)
else:
    print('KHÔNG có file đăng nhập theo nhân sự: Active giữ cách cũ (có đơn)')
B['asof']=mx.strftime('%Y-%m-%d')
from zoneinfo import ZoneInfo
B['upd']=dt.datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).strftime('%Y-%m-%d %H:%M')
B['note']='Online đến '+mx.strftime('%d/%m')+(' · Offline (file cấp đơn) đến '+WBMX.strftime('%d/%m')+' · SME theo đợt đến 02/12' if WB else ' · Offline/SME đến 02/12 (chưa có dữ liệu cấp đơn mới) · Đơn mới từ 03/12 chưa có tên sản phẩm')
assert len(QT['q3'])==len(dic['q3']) and len(QT['q2'])==len(dic['q2']) and len(QT['q1'])==len(dic['q1'])
# Đơn 'chờ cấp' (ảnh chụp chocap_raw) mà nay đã có dòng 'đã cấp' cùng số HĐ -> bỏ dòng chờ cấp để không tính hai lần
_nz=lambda t:re.sub(r'[\s‐‑–\-/_.]+','',str(t)).upper()
_iss={_nz(k[0]) for i_,k in enumerate(KD) if k and k[0] and R[i_][10]==0}
_keep=[i_ for i_,r_ in enumerate(R) if not(r_[10]==1 and KD[i_] and _nz(KD[i_][0]) in _iss)]
print('bỏ dòng chờ cấp đã được cấp:',len(R)-len(_keep))
KD=[KD[i_] for i_ in _keep];R[:]=[R[i_] for i_ in _keep]
# Gắn lại đại lý cho các dòng nạp lúc chưa có trong danh sách (vd. VCD/quản lý có tài khoản nhưng chưa có đơn nào trước đó) -> đúng kênh (vd. Neo), không rơi vào "H.O — chưa phân loại"
_fx=_left=0
for r_o,sale_,ym_ in UNKR:
    ai_=-1
    if re.fullmatch(r'\d{8,11}',str(sale_)):ai_=agent_of(sale_,ym_)
    elif sale_ and canon(sale_) in byn:ai_=byn[canon(sale_)]
    if ai_>=0:
        r_=r_o;r_[12]=ai_;r_[0]=A[ai_][0];r_[3],r_[4],r_[5]=A[ai_][3],A[ai_][4],A[ai_][5];_fx+=1
    else:
        c_=str(sale_).strip().upper();s_=S.get(c_) if re.fullmatch(r'\d{8,11}',c_) else None
        if s_ and KENH2CH.get(sv(s_.get('Kenh'))):         # tài khoản cũ có trong danh sách tài khoản nhưng chưa có trong dữ liệu gốc: lấy kênh + cây quản lý từ danh sách
            r_=r_o;r_[0]=e('ch',KENH2CH[sv(s_['Kenh'])]);t_=tiers_num(c_) or resolve(c_)
            if t_:r_[3],r_[4],r_[5]=ids3(t_)
            _fx2=globals().get('_fx2',0)+1;globals()['_fx2']=_fx2
        else:_left+=1;pass
print('gắn lại đại lý cho dòng đơn chưa rõ người bán:',_fx,'| gắn theo kênh trong danh sách tài khoản:',globals().get('_fx2',0),'| còn chưa gắn được:',_left)
_ck=0
_uh=e('ch','H.O — chưa phân loại')
for r_ in R:
    if r_[12]>=0 and r_[0]==_uh and A[r_[12]][0]!=_uh:r_[0]=A[r_[12]][0];_ck+=1
print('sửa kênh cho dòng đơn đã có đại lý nhưng đang ở "H.O — chưa phân loại":',_ck)
# Đồng nhất cây tổ chức: đơn của mọi tháng (kể cả ≤30/11 do bản gốc dựng theo phân cấp cũ) lấy theo cây HIỆN TẠI trong Excel phân cấp của đúng đại lý bán đơn đó.
#   Nếu không làm vậy cùng một đội bán vẫn nằm ở VCD khác nhau giữa các tháng -> so sánh vs LM / vs LYSM bị sai (vd. +>999%).
HRQ={}
for i_,k_ in CODE_AT.items():
    if re.fullmatch(r'\d+',str(k_)):
        t_=tiers_num(str(k_))
        if t_:HRQ[i_]=ids3(t_)
_ca=0
for i_,q_ in HRQ.items():
    if tuple(A[i_][3:6])!=tuple(q_):_ca+=1
    A[i_][3],A[i_][4],A[i_][5]=q_
_cr=0
for r_ in R:
    q_=HRQ.get(r_[12])
    if q_ and (r_[3],r_[4],r_[5])!=q_:r_[3],r_[4],r_[5]=q_;_cr+=1
print('đồng nhất cây tổ chức theo Excel phân cấp: đại lý đổi nhãn',_ca,'| dòng đơn đổi nhãn',_cr)
# Đại lý mới chỉ có mã (tên đang là số điện thoại) -> lấy họ tên từ sales_agent
_nn=0
for i_,n_ in enumerate(AN):
    s_=S.get(str(n_).strip().upper()) if re.fullmatch(r'\d{8,}',str(n_).strip()) else None
    if s_ and sv(s_.get('Ho ten')):AN[i_]=canon(s_['Ho ten']);_nn+=1
print('đặt lại tên đại lý đang hiển thị bằng mã:',_nn)
# Thăng chức: những người dưới đây lên Cấp 1 · VCD. Chính họ và toàn bộ nhân sự đang ở nhánh Cấp 3 của họ -> (VCD,VCD,VCD) (quy ước như VCD khác: người bán trực tiếp mang bộ ba của quản lý)
PROMOTE_VCD=[]
_bs=lambda v:re.sub(r'\s*\([^()]*\)(\s*·\d+)?\s*$','',str(v)).strip()
for nm_ in PROMOTE_VCD:
    h1=[i_ for i_,x_ in enumerate(dic['q1']) if _bs(x_)==nm_]
    if not h1:print('thăng VCD: không thấy',nm_);continue
    V=(e('q3',nm_),e('q2',nm_),e('q1',nm_));na=nr=0;pidx=set()
    for i_,a_ in enumerate(A):
        if a_[5] in h1:
            a_[3],a_[4],a_[5]=V;na+=1;pidx.add(i_)
            if AN[i_]==nm_:a_[6]=3
    for X_ in(R,B['N']):
        for r_ in X_:
            if r_[5] in h1 or (X_ is R and r_[12] in pidx):r_[3],r_[4],r_[5]=V;nr+=1
    print('thăng VCD',nm_,'| nhân sự:',na,'| dòng đơn/tái tục:',nr)
# (16/12) Làm đầy thông tin Danh sách HĐ từ file hợp đồng (Online/Offline) đầy đủ:
#  (1) dòng chưa có Số HĐ -> ghép với HĐ 'Đã cấp' chưa dùng theo (ngày thanh toán, số tiền);  (2) 'Người được BH' -> MÃ KH ẩn danh (băm tên NMBH, KHÔNG hiện tên thật)
import hashlib
_ct=json.load(open(CT[0])) if CT else []
_cs={sv(x['So HD nha BH'])or x['Ma HD Affina']:x for x in _ct if x['Loai HD']=='Online'}
_pay={}
for p_ in P:
    if p_['TT thanh toan']=='Thành công':_pay.setdefault(p_['Ma HD Affina'],p_)
_used={k_[0] for k_ in KD if k_ and k_[0]}
_c2=C.defaultdict(list)
for mid_,x_ in ((x['Ma HD Affina'],x) for x in _ct if x['Loai HD']=='Online' and x['Trang thai']=='Đã cấp'):
    hd_=sv(x_['So HD nha BH'])or mid_
    if hd_ in _used or mid_ not in _pay:continue
    d_=pdate(_pay[mid_]['Ngay thanh toan']);_c2[(mi(d_),d_.day,round(num(_pay[mid_]['So tien'])))].append((hd_,x_))
_f1=_f2=0
def _kh(name):   # 17/12: sếp yêu cầu hiện TÊN khách (chuẩn hóa chữ hoa/thường); dữ liệu nằm trong gói mã hóa theo phân quyền
    t=re.sub(r'\s+',' ',str(name or '')).strip()
    if not t or t.lower() in('nan','none'):return ''
    return t.title() if t.isupper() else t
for i_,r_ in enumerate(R):
    k_=KD[i_]
    if (not k_ or not k_[0]) and r_[10]==0 and r_[9]==1:
        L_=_c2.get((r_[6],r_[7],r_[8]))
        if L_:hd_,x_=L_.pop(0);KD[i_]=[hd_,_kh(x_['Ten NMBH']),'M'];_f1+=1;continue
    if k_ and k_[0] and not k_[1]:
        x_=_cs.get(k_[0])
        if x_ and x_.get('Ten NMBH'):KD[i_]=[k_[0],_kh(x_['Ten NMBH']),'M'];_f2+=1
_f3=0
for i_,k_ in enumerate(KD):          # dòng còn lại có tên (đơn Offline từ workbook) = Người được BH
    if k_ and len(k_)==2 and k_[1]:
        KD[i_]=[k_[0],_kh(k_[1]),'D'];_f3+=1
print('gắn nhãn Người được BH (offline):',_f3)
print('Danh sách HĐ: ghép thêm số HĐ',_f1,'| gán mã KH ẩn danh',_f2)
# (18/12) TRA TÊN khách cho dòng còn mang tên ẩn danh ("Khách 000123") hoặc trống, theo SỐ HĐ (hoặc mã HĐ Affina):
#   ưu tiên: contract (người mua) > renewal / danh sách tái tục (người mua HĐ cũ/mới) > file cấp đơn Offline PTI (người mua; nếu chỉ có người được BH thì gắn nhãn 'D').
#   Năm 2022–2024 và đơn không có số HĐ trong các nguồn trên: giữ nguyên ẩn danh.
def _sn(x_):return re.sub(r'\s+','',str(x_ or '')).replace('\u2010','-').replace('\u2011','-').upper()
_anon=lambda t_:(not t_) or bool(re.match(r'^(KH|Kh[aáà]ch( hàng)?)\s*\d+',str(t_).strip(),re.I))
_NMS,_NMI={},{}
def _put(so_,id_,name_,lab_,src_):
    nm_=_kh(name_)
    if not nm_ or _anon(nm_):return
    if str(so_ or '').strip() not in('','nan','None','null'):_NMS.setdefault(_sn(so_),(nm_,lab_,src_))
    if str(id_ or '').strip() not in('','nan','None','null'):_NMI.setdefault(str(id_).strip(),(nm_,lab_,src_))
for x_ in _ct:_put(x_.get('So HD nha BH'),x_.get('Ma HD Affina'),x_.get('Ten NMBH'),'M','contract')
for pat_,tag_ in(('renewal*','renewal'),('danh_sach_*tai_tuc*','ds_tai_tuc')):
    for f_ in glob.glob(os.path.join(DATA,pat_)):
        for x_ in json.load(open(f_)):
            _put(x_.get('So HD cu'),x_.get('Ma HD cu'),x_.get('Ten NMBH'),'M',tag_)
            _put(x_.get('So HD tai tuc'),x_.get('Ma HD tai tuc'),x_.get('Ten NMBH'),'M',tag_)
if WB and os.path.exists(WB):
    import warnings,openpyxl;warnings.filterwarnings('ignore')
    # sheet: (các cột số HĐ, cột người mua, cột người được BH)
    _CFG={'Chi bù':([30,29],9,2),'Hủy':([29,30],9,2),'Du lịch':([18],14,2),'Sức khỏe':([29,30],9,2),'Bản sao của Sức khỏe':([29,30],9,2),'Bao hiem oto':([22],2,2),'BHYTBHXH':([16],9,2),'Thông tin cấp Bảo hiểm xe máy':([23],5,5),'Bảo hiểm rủi ro':([3],2,2)}
    _wx=openpyxl.load_workbook(WB,read_only=True)
    _pti_buy,_pti_ins={},{}
    for sh_,(socs_,bc_,ic_) in _CFG.items():
        if sh_ not in _wx.sheetnames:continue
        for r_ in _wx[sh_].iter_rows(values_only=True):
            for j_ in socs_:
                if j_<len(r_) and isinstance(r_[j_],str) and r_[j_].strip():
                    b_=r_[bc_] if bc_<len(r_) else None;i2_=r_[ic_] if ic_<len(r_) else None
                    if b_ not in(None,''):_pti_buy.setdefault(_sn(r_[j_]),b_)
                    elif i2_ not in(None,''):_pti_ins.setdefault(_sn(r_[j_]),i2_)
    for k2_,v2_ in _pti_buy.items():
        nm_=_kh(v2_)
        if nm_ and not _anon(nm_):_NMS.setdefault(k2_,(nm_,'M','PTI'))
    for k2_,v2_ in _pti_ins.items():
        nm_=_kh(v2_)
        if nm_ and not _anon(nm_):_NMS.setdefault(k2_,(nm_,'D','PTI'))
_tn=C.Counter();_still=C.Counter()
for i_,k_ in enumerate(KD):
    if not k_ or not k_[0] or not _anon(k_[1]):continue
    v_=_NMS.get(_sn(k_[0])) or _NMI.get(str(k_[0]).strip())
    if v_:KD[i_]=[k_[0],v_[0],v_[1]]+list(k_[3:]);_tn[v_[2]]+=1
    else:_still[R[i_][6]//12]+=1
print('TRA TÊN khách:',sum(_tn.values()),dict(_tn),'| còn ẩn danh/trống theo năm:',dict(sorted(_still.items())))
# (17/12) SME theo đợt: dòng có Tên sale là MÃ SỐ (vd. 0909420578) mà đang "(Chưa gán)" -> gán theo mã nhân sự (người bán + cây quản lý)
try:
    _sm=pd.read_excel(os.path.join(RAW,'capdon.xlsx'),sheet_name='SME (theo đợt TT)')
    _smc=e('ch','SME') if 'SME' in dic['ch'] else -1;_nsm=0
    for _,x_ in _sm.iterrows():
        cd_=str(x_['Tên sale']).strip()
        if not re.fullmatch(r'\d{8,11}',cd_):continue
        d_=pd.to_datetime(x_['Ngày thanh toán'],errors='coerce')
        if pd.isna(d_) or pd.isna(x_['Số tiền thanh toán']):continue
        ai_=agent_of(cd_,mi(d_.to_pydatetime()))
        if ai_<0:continue
        ph_=round(float(x_['Số tiền thanh toán']))
        for r_ in R:
            if r_[12]<0 and r_[0]==_smc and r_[6]==mi(d_.to_pydatetime()) and r_[7]==d_.day and r_[8]==ph_:
                r_[12]=ai_;r_[3],r_[4],r_[5]=A[ai_][3],A[ai_][4],A[ai_][5];_nsm+=1;break
    print('SME theo đợt: gán người bán theo mã nhân sự:',_nsm)
except Exception as ex_:print('SME theo mã: bỏ qua',repr(ex_)[:100])
# (17/12) Dòng nhập từ Excel offline thiếu người bán (kênh "H.O — chưa phân loại") nhưng cùng số HĐ có trong file contract online -> lấy người bán / kênh / cây từ contract
try:
    _nzz=lambda t:re.sub(r'[\s‐‑–\-/_.]+','',str(t)).upper()
    _byhd={}
    for _x in _CJ.values():
        _h=sv(_x.get('So HD nha BH'));_c=sv(_x.get('Ma sale'))
        if _h and re.fullmatch(r'\d{8,11}',_c):_byhd[_nzz(_h)]=_c
    _uh2=e('ch','H.O — chưa phân loại');_nfx=0
    for _i,_r in enumerate(R):
        if _r[12]>=0 and _r[0]!=_uh2:continue
        _k=KD[_i]
        if not _k:continue
        _c=_byhd.get(_nzz(_k[0]))
        if not _c:continue
        _a=agent_of(_c,_r[6])
        if _a<0:continue
        _r[12]=_a;_r[0]=A[_a][0];_r[3],_r[4],_r[5]=A[_a][3],A[_a][4],A[_a][5];_nfx+=1
    print('gán người bán/kênh cho dòng Excel thiếu người bán, theo số HĐ trong contract:',_nfx)
except Exception as ex_:print('gán theo số HĐ contract: bỏ qua',repr(ex_)[:100])
# (17/12) Làm đầy SẢN PHẨM còn "(Chưa xác định)":
#  (a) tra theo số HĐ trong file cấp đơn Excel (cột Sản phẩm / Chương trình) + quy đổi thêm tên BHXM, ô tô, BHYTTN...
#  (b) đơn Online có trong file contract: suy từ MÃ SẢN PHẨM qua (giá = Tổng phí/Số HĐ trong file channel) × (quyền bán theo Channel ID) — chỉ nhận khi ra đúng 1 sản phẩm
def _wbname(sh,sp,pg):
    s_=(sp or '').upper();g_=(pg or '').upper()
    if 'BHXM' in s_ or sh.startswith('Thông tin cấp Bảo hiểm xe máy'):return 'TNDS xe máy'
    if sh=='Bao hiem oto' or re.fullmatch(r'Ô TÔ|OTO',s_):
        if re.search(r'LÁI|PHỤ XE|NGƯỜI NGỒI',g_):return 'Lái/phụ xe & người ngồi trên xe'
        if re.search(r'VẬT CHẤT|THIỆT HẠI',g_):return 'Vật chất xe ô tô'
        return 'TNDS ô tô'
    if 'BHYTHGD' in s_:return 'BHYT hộ gia đình'
    if 'BHYTTN' in s_:return 'BHYT tự nguyện'
    if 'BHXH' in s_:return 'BHXH tự nguyện'
_WBSP={}
if WB:
    for sh_,h_,lbr_,m_ in SPEC:
        df_=rd(sh_,h_);cc2_={k:cl(df_,*v) for k,v in m_.items()};pc_=cl(df_,'Chương trình','Chương trình bảo hiểm','Chương trình tham gia')
        for ix_ in range(len(df_)):
            r_=df_.iloc[ix_];hd_=sv(r_[cc2_['hd']]) if cc2_.get('hd') else ''
            if hd_:_WBSP.setdefault(hd_,(sh_,sv(r_[cc2_['sp']]) if cc2_.get('sp') else '',sv(r_[pc_]) if pc_ else ''))
_n_a=_n_b=0
for i_,r_ in enumerate(R):
    if r_[2]!=UNK_SP or not KD[i_] or not KD[i_][0]:continue
    w_=_WBSP.get(KD[i_][0])
    if w_:
        nm_=_wbname(*w_)
        if nm_:r_[2]=dic['sp'].index(nm_) if nm_ in dic['sp'] else e('sp',nm_);_n_a+=1
try:
    _chf=json.load(open(g('channel*')));_mpf=json.load(open(g('mapping_san_pham*')));_qbf=json.load(open(g('quyen_ban*')))
    _num=lambda x_:int(str(x_).replace(',','')) if str(x_ or '').replace(',','').lstrip('-').isdigit() else 0
    _inf={x_['Ma san pham']:x_ for x_ in _mpf};_pr=C.defaultdict(set);_alw=C.defaultdict(set)
    for x_ in _chf:
        n_=_num(x_['So HD']);t_=_num(x_['Tong phi'])
        if n_>=1 and t_%n_==0:_pr[t_//n_].add(x_['Ma san pham'])
    for x_ in _qbf:_alw[x_['Channel ID']].add(x_['Ma san pham'])
    def _nm(c_):
        t_=_inf[c_].get('Ten san pham (chuong trinh)') or '';n_=SPMAP(t_,t_)
        return 'Sức Khoẻ Tâm An (SKTA)' if n_.startswith('Sức Khoẻ Tâm An') else n_
    for i_,r_ in enumerate(R):
        if r_[2]!=UNK_SP or not r_[9] or not KD[i_] or not KD[i_][0]:continue
        x_=_cs.get(KD[i_][0])
        if not x_:continue
        cand_=set()
        for f_ in (_num(x_['Phi goc']),_num(x_['Phi phai thu']),r_[8]):cand_|=_pr.get(f_,set())
        cid_=x_.get('Channel ID') or '';c2_={c for c in cand_ if c in _alw.get(cid_,())} if cid_ else cand_
        nms_={_nm(c) for c in (c2_ or cand_) if c in _inf}
        if len(nms_)==1:
            nm_=next(iter(nms_))
            if nm_ in dic['sp'] and nm_!='(Chưa xác định)':r_[2]=dic['sp'].index(nm_);_n_b+=1
except Exception as ex_:print('suy sản phẩm theo mã SP: bỏ qua',repr(ex_)[:120])
#  (c) cùng DÃY SỐ HĐ (tiền tố bỏ số cuối, chuẩn hóa năm) với các đơn đã biết sản phẩm: nhận khi >=5 đơn đã biết và >=97% cùng một sản phẩm
_pf=lambda h_:re.sub(r'/\d{2}/','/YY/',re.sub(r'\d+$','',h_))
_kn=C.defaultdict(C.Counter)
for i_,r_ in enumerate(R):
    if r_[2]!=UNK_SP and KD[i_] and KD[i_][0] and _pf(KD[i_][0]):_kn[_pf(KD[i_][0])][r_[2]]+=1
_n_c=0
for i_,r_ in enumerate(R):
    if r_[2]!=UNK_SP or not KD[i_] or not KD[i_][0]:continue
    cn_=_kn.get(_pf(KD[i_][0]))
    if cn_:
        sp_,c_=cn_.most_common(1)[0];t_=sum(cn_.values())
        if t_>=5 and c_/t_>=0.97:r_[2]=sp_;_n_c+=1
for i_,r_ in enumerate(R):
    if r_[2]==UNK_SP and KD[i_] and KD[i_][0]:
        h_=KD[i_][0];nm_='BHXH tự nguyện' if h_.startswith('AFFBHXH') else 'BHYT hộ gia đình' if h_.startswith('AFFBHYT') else None
        if nm_:r_[2]=dic['sp'].index(nm_);_n_c+=1
print('sản phẩm làm đầy theo dãy số HĐ:',_n_c)
#  (d) đoán theo MỨC PHÍ: sản phẩm phổ biến nhất của các đơn đã biết cùng mức phí và cùng loại (Online/Offline) -> gắn cờ "suy luận" (KD[i][3]=1) để hiển thị nhãn
_kf=C.defaultdict(C.Counter)
for r_ in R:
    if r_[2]!=UNK_SP:_kf[(r_[8],r_[9])][r_[2]]+=1
_n_d=0
for i_,r_ in enumerate(R):
    if r_[2]==UNK_SP and _kf.get((r_[8],r_[9])):
        r_[2]=_kf[(r_[8],r_[9])].most_common(1)[0][0]
        k_=list(KD[i_] or ['','','']);k_+=['']*(3-len(k_));KD[i_]=k_[:3]+[1];_n_d+=1
print('sản phẩm suy luận theo mức phí (gắn nhãn):',_n_d)
print('sản phẩm làm đầy: theo Excel',_n_a,'| theo mã SP/giá',_n_b,'| còn chưa xác định',sum(1 for r_ in R if r_[2]==UNK_SP),'/',len(R))
assert len(A)==len(AN) and len(KD)==len(R);B['K']=KD
open('build/data.js','w').write(json.dumps(B,ensure_ascii=False,separators=(',',':')))
print('có số HĐ:',sum(1 for k in KD if k),'/',len(KD));print('asof',B['asof'],'chờ cấp',nck,dict(nfix),'R',len(R),'A',len(A))
