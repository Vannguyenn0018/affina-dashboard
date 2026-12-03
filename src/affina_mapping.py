"""Mapping chức danh -> cấp quản lý cho dashboard (nguồn duy nhất, sửa tại đây).

Số cấp theo cách đặt tên trong dashboard:
  3 = Cấp 1 · VCD/SBDD   2 = Cấp 2 · BDD   1 = Cấp 3 · BDM   0 = người bán (DSA/CTV/AG/TSA...)
"""
TOP = {'CEO', 'BOD'}                                   # Ban điều hành: KHÔNG vào 3 bộ lọc
L3 = {'HEAD', 'GDPTKD', 'GDPTKD - HOBD', 'CD', 'SED', 'CẤP 1'}                      # VCD/SBDD
L2 = {'BDD', 'GĐKD CC', 'SD', 'MANAGER', 'CẤP 2', 'RMD', 'QUẢN LÝ TEAMLEAD'}        # BDD
L1 = {'BDM', 'QLKD', 'QLKD CC', 'SM', 'TEAMLEAD', 'RMM'}                            # BDM
# 'QUẢN LÝ' (kênh Smart Insurtech) xét theo vị trí: gần người bán nhất = BDM, người trên nó = BDD
TIER_OF = {**{t: 3 for t in L3}, **{t: 2 for t in L2}, **{t: 1 for t in L1}}
BLANK = ('', '(trống)', 'nan', 'None', 'NaN', '(Chưa gán)')


def tier(a):
    """Tầng của một nhân sự (dùng cho Manpower/Inforce). CEO/BOD vẫn tính ở tầng 3 như cũ."""
    c = (a.get('cd') or '').upper()
    if c in TOP: return 3
    if c == 'QUẢN LÝ': return 1
    return TIER_OF.get(c, 0)


def retier(cands, virtual, inactive=frozenset()):
    """Gán lại (q3, q2, q1) = (VCD/SBDD, BDD, BDM) cho 1 dòng, KHÔNG để trống.

    cands   : [(tên, chức danh viết hoa hoặc None, tầng gợi ý)] theo thứ tự gần người bán -> xa
              (có thể có chính người bán ở đầu nếu họ là quản lý)
    virtual : nhãn dùng khi hoàn toàn không có quản lý, vd 'Core Agency – Chưa phân cấp'
    inactive: tên đã nghỉ/khóa -> bỏ qua (chỉ dùng cho cây hiện tại, không dùng cho đơn đã bán)

    Quy tắc:
      1. Xếp từng người vào cấp theo CHỨC DANH (bảng L1/L2/L3), duyệt từ gần ra xa,
         cấp phải tăng dần; trùng cấp thì lấy người gần nhất. Chức danh người bán/CEO/BOD bị bỏ qua.
      2. Cấp thiếu -> lấy người ở cấp lân cận gần nhất; cách đều thì lấy cấp cao hơn.
      3. Không có ai -> nhãn `virtual`.
    """
    asg, hi = {}, 0
    for name, title, hint in cands:
        if not name or name in BLANK or name in inactive: continue
        T = (title or '').upper()
        if T in TOP: continue
        if T == 'QUẢN LÝ': t = 1 if 1 not in asg else 2
        elif T: t = TIER_OF.get(T)          # chức danh người bán -> None -> bỏ qua
        else: t = hint or None              # không tra được chức danh -> dùng vị trí cũ
        if not t or t in asg or t <= hi: continue
        asg[t] = name; hi = t
    if not asg: return virtual, virtual, virtual
    for t in (3, 2, 1):
        if t not in asg:
            asg[t] = asg[sorted(asg, key=lambda x: (abs(x - t), -x))[0]]
    return asg[3], asg[2], asg[1]
