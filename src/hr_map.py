"""Đọc file Excel nhân sự đã phân cấp (nguồn ĐÚNG) -> tra Cấp 1/2/3 theo mã code sale.

File: sheet 'Dữ liệu phân cấp' với các cột
  Mã code sale | QL - Mã code | Chức danh | Họ tên | Channel | Vai trò chuẩn hóa |
  Cấp 1 · VCD/SBDD | Cấp 2 · BDD | Cấp 3 · BDM | ...
Mỗi ô Cấp 1/2/3 có dạng 'Họ tên (mã code)' hoặc nhãn ảo ('Core Agency – Chưa phân cấp', '… – Ban điều hành').

Nhãn hiển thị trong bộ lọc: 'Họ tên (Chức danh)', ví dụ 'Trần Long (Head)', 'Châu Văn Phước (GDPTKD - HOBD)'.
Hai người khác mã nhưng trùng cả tên lẫn chức danh được thêm 4 số cuối mã code để không bị gộp: 'Nguyễn Thị Hường (QLKD) ·0392'.
"""
import re
import collections as C
import unicodedata as U

import pandas as pd

SHEET = 'Dữ liệu phân cấp'
C1, C2, C3 = 'Cấp 1 · VCD/SBDD', 'Cấp 2 · BDD', 'Cấp 3 · BDM'
ROLE_TIER = {'Cấp 1 · VCD/SBDD': 3, 'Cấp 2 · BDD': 2, 'Cấp 3 · BDM': 1, 'Ban điều hành': 3, 'Người bán': 0}


def k9(c):
    """Chuẩn hóa mã code: bỏ '.0', bỏ số 0 đầu, None nếu trống."""
    if c is None or (isinstance(c, float) and pd.isna(c)):
        return None
    s = str(c).strip()
    if s.endswith('.0'):
        s = s[:-2]
    s = s.lstrip('0')
    return s or None


def canon(v):
    """Giống canon() trong prep.py: gộp khoảng trắng, viết hoa chữ cái đầu mỗi từ."""
    v = re.sub(r'\s+', ' ', U.normalize('NFC', str(v)).strip())
    return ' '.join(w[:1].upper() + w[1:].lower() for w in v.split(' '))


def _code_in_cell(s):
    m = re.search(r'\((\d+)\)\s*$', str(s))
    return k9(m.group(1)) if m else None


class HR:
    def __init__(self, path):
        df = pd.read_excel(path, sheet_name=SHEET, dtype=str)
        df['k'] = df['Mã code sale'].map(k9)
        df = df[df.k.notna()].drop_duplicates('k')
        self.rows = {r['k']: r for _, r in df.iterrows()}
        # nhãn: tên + chức danh, xử lý trùng
        base = {k: f"{canon(r['Họ tên'])} ({str(r['Chức danh']).strip()})" for k, r in self.rows.items()}
        cnt = C.Counter(base.values())
        self._lab = {k: (b if cnt[b] == 1 else f"{b} ·{k[-4:].rjust(4, '0')}") for k, b in base.items()}
        # tra theo tên (chỉ dùng khi tên là duy nhất) cho phần dự phòng
        byname = C.defaultdict(list)
        for k, r in self.rows.items():
            byname[canon(r['Họ tên'])].append(k)
        self._byname = {n: v[0] for n, v in byname.items() if len(v) == 1}
        self.n_people = len(self.rows)

    def label(self, code):
        return self._lab.get(k9(code))

    def label_by_name(self, name):
        k = self._byname.get(canon(name)) if name else None
        return self._lab.get(k) if k else None

    def tiers(self, seller_code):
        """(q3, q2, q1) = (Cấp 1 VCD/SBDD, Cấp 2 BDD, Cấp 3 BDM) theo Excel, hoặc None nếu mã không có trong file."""
        r = self.rows.get(k9(seller_code))
        if r is None:
            return None
        out = []
        for col in (C1, C2, C3):
            cell = str(r[col]).strip()
            k = _code_in_cell(cell)
            out.append(self._lab.get(k, cell) if k else cell)  # nhãn ảo giữ nguyên
        return tuple(out)

    def role(self, seller_code):
        """Tầng nhân sự (3=VCD/SBDD, 2=BDD, 1=BDM, 0=người bán) theo cột 'Vai trò chuẩn hóa'; None nếu không có trong file."""
        r = self.rows.get(k9(seller_code))
        return None if r is None else ROLE_TIER.get(str(r['Vai trò chuẩn hóa']).strip())
