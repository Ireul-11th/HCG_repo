# -*- coding: utf-8 -*-
"""Hệ chuyên gia tư vấn đăng ký học phần - ngành Trí tuệ nhân tạo (VKU, khóa 2024).

Rule-Based Expert System:
  - Cơ sở tri thức : courses_ai_2024.json (CTĐT) + config.json (quy chế) + các luật trong file này
  - Bộ suy diễn    : forward chaining chia tầng (stratified), chạy từng tầng đến khi không sinh thêm sự kiện
  - Giải thích     : mọi sự kiện mới đều ghi lại (luật nào, vì sao) -> in ra "truy vết"

Chạy:  python main.py --sv sv1        (xem sinh viên mẫu trong sinh_vien_mau.json)
       python main.py --all
"""
import argparse
import json
from pathlib import Path

BASE = Path(__file__).parent
DATA = json.load(open(BASE / "courses_ai_2024.json", encoding="utf-8"))
CFG = json.load(open(BASE / "config.json", encoding="utf-8"))
COURSES = {c["id"]: c for c in DATA["courses"]}

# ---------------------------------------------------------------------------
# TRI THỨC DO NHÓM TỰ XÂY (KHUYẾN NGHỊ, KHÔNG PHẢI QUY ĐỊNH CỦA CTĐT) - cần xác nhận với GV/cố vấn
# môn : [các môn nên học trước]
KHUYEN_NGHI = {
    "AI2003": ["NS1010", "NS1011", "NS1013"],  # Toán cho học máy 1
    "AI2012": ["AI2003"],                      # Toán cho học máy 2
    "AI2013": ["AI2001", "AI2003"],            # Học máy
    "AI2014": ["AI2013"],                      # Học sâu
    "AI2023": ["AI2014"],                      # Thị giác máy tính
    "AI2022": ["AI2014"],                      # Xử lý ngôn ngữ tự nhiên
    "AI2025": ["AI2013"],                      # Học tăng cường
    "AI2024": ["AI2004"],                      # Hệ chuyên gia
    "AI2029": ["AI2013"],                      # Hệ khuyến nghị
}
# nhãn hướng quan tâm của các môn tự chọn
TAGS = {
    "AI2023": ["thi_giac"], "AI2022": ["nlp"], "CE2037": ["robot"],
    "AI2025": ["robot", "hoc_tang_cuong"], "AI2029": ["khuyen_nghi", "du_lieu"],
    "AI2026": ["du_lieu"], "AI2027": ["du_lieu"], "AI2030": ["du_lieu"],
    "AI2029_b": ["du_lieu"], "AI2031": ["du_lieu"], "AI2024": ["he_thong_thong_minh"],
}

# ---------------------------------------------------------------------------
# Hàm tiện ích trên cơ sở tri thức
def vai_tro(c, dh):
    return c["vai_tro"].get(dh) or c["vai_tro"].get("chung")

def bat_buoc(c, dh):
    r = vai_tro(c, dh)
    return r is not None and (r["loai"] == "bat_buoc" or "tự chọn bắt buộc" in r["nhom"].lower())

def tu_do(c, dh):
    r = vai_tro(c, dh)
    return r is not None and "tự do" in r["nhom"].lower()

def hk_goi_y(c, dh):
    r = vai_tro(c, dh)
    return r["hoc_ky_goi_y"] if r else None

DEP = {}  # môn -> các môn phụ thuộc vào nó (cứng hoặc khuyến nghị)
for _c in COURSES.values():
    for _p in _c["hoc_truoc"] + _c["tien_quyet"] + KHUYEN_NGHI.get(_c["id"], []):
        DEP.setdefault(_p, set()).add(_c["id"])

# ---------------------------------------------------------------------------
# KHUNG LUẬT
RULES = []

def rule(rid, tang, mota):
    def deco(fn):
        RULES.append({"id": rid, "tang": tang, "mota": mota, "fn": fn})
        return fn
    return deco

def facts_of(wm, kind):
    return [f for f in wm if f[0] == kind]

def tong_diem(wm, cid):
    return sum(f[3] for f in wm if f[0] == "diem" and f[1] == cid)

# --- Tầng 0: tình trạng sinh viên -------------------------------------------
@rule("W1", 0, "Điểm vắng vượt ngưỡng -> cảnh báo học vụ")
def w1(wm, ctx):
    sv = ctx["sv"]
    d = sv.get("vang_khong_phep", 0) * CFG["diem_vang_khong_phep"] + sv.get("vang_co_phep", 0) * CFG["diem_vang_co_phep"]
    if d > CFG["nguong_diem_vang"]:
        yield ("canh_bao", "vang"), f"điểm vắng = {d:g} > {CFG['nguong_diem_vang']} (vắng KP tính 1, có phép tính 0,5)"

@rule("W2", 0, "Không đóng học phí đúng hạn -> cảnh báo, chặn đăng ký")
def w2(wm, ctx):
    if not ctx["sv"].get("dong_hoc_phi_dung_han", True):
        yield ("canh_bao", "hoc_phi"), "chưa đóng học phí đúng thời hạn"
        if CFG["chan_dang_ky_neu_no_hoc_phi"]:
            yield ("chan_dang_ky",), "chưa đóng học phí nên chưa được đăng ký học phần"

# --- Tầng 1: loại môn không xét ---------------------------------------------
@rule("R01", 1, "Môn đã đạt -> không đăng ký lại")
def r01(wm, ctx):
    for cid in ctx["sv"]["da_dat"]:
        if cid in COURSES:
            yield ("loai", cid, "da_dat"), "đã đạt trước đó"

@rule("R02", 1, "Môn không thuộc định hướng của sinh viên -> loại")
def r02(wm, ctx):
    for cid, c in COURSES.items():
        if vai_tro(c, ctx["dh"]) is None:
            yield ("loai", cid, "ngoai_dinh_huong"), "không thuộc định hướng đang theo"

# --- Tầng 2: luật cứng (CTĐT) ------------------------------------------------
@rule("R03", 2, "Chưa đạt môn học trước/tiên quyết (CTĐT) -> chặn")
def r03(wm, ctx):
    loai = {f[1] for f in facts_of(wm, "loai")}
    for cid, c in COURSES.items():
        if cid in loai:
            continue
        thieu = [p for p in c["hoc_truoc"] + c["tien_quyet"] if p not in ctx["da_dat"]]
        if thieu:
            ten = ", ".join(f"{p} ({COURSES[p]['ten']})" for p in thieu)
            yield ("chan", cid, tuple(thieu)), f"chưa đạt môn học trước: {ten}"

# --- Tầng 3: ứng viên + luật mềm ---------------------------------------------
@rule("R04", 3, "Không bị loại và không bị chặn -> là môn đủ điều kiện")
def r04(wm, ctx):
    bad = {f[1] for f in facts_of(wm, "loai")} | {f[1] for f in facts_of(wm, "chan")}
    for cid in COURSES:
        if cid not in bad:
            yield ("ung_vien", cid), "đủ điều kiện đăng ký"

@rule("R05", 3, "Chưa học các môn nên học trước (khuyến nghị) -> cảnh báo mềm")
def r05(wm, ctx):
    bad = {f[1] for f in facts_of(wm, "loai")} | {f[1] for f in facts_of(wm, "chan")}
    for cid, prev in KHUYEN_NGHI.items():
        if cid in bad or cid not in COURSES:
            continue
        thieu = [p for p in prev if p not in ctx["da_dat"]]
        if thieu:
            ten = ", ".join(f"{p} ({COURSES[p]['ten']})" for p in thieu)
            yield ("thieu_kn", cid, tuple(thieu)), f"nên học trước: {ten}"

# --- Tầng 4: tính điểm ưu tiên ----------------------------------------------
def _ung(wm):
    return [f[1] for f in facts_of(wm, "ung_vien")]

@rule("S1", 4, "Môn bắt buộc từng rớt -> ưu tiên học lại (+5)")
def s1(wm, ctx):
    for cid in _ung(wm):
        if cid in ctx["sv"].get("rot", []) and bat_buoc(COURSES[cid], ctx["dh"]):
            yield ("diem", cid, "S1", 5), "môn bắt buộc đã rớt, cần học lại"

@rule("S2", 4, "Môn bắt buộc đã quá học kỳ lộ trình -> chậm tiến độ (+4)")
def s2(wm, ctx):
    for cid in _ung(wm):
        c = COURSES[cid]
        hk = hk_goi_y(c, ctx["dh"])
        if hk and hk < ctx["sv"]["hoc_ky"] and bat_buoc(c, ctx["dh"]):
            yield ("diem", cid, "S2", 4), f"lộ trình là HK{hk}, nay đã HK{ctx['sv']['hoc_ky']}"

@rule("S3", 4, "Môn đúng học kỳ theo lộ trình (+3)")
def s3(wm, ctx):
    for cid in _ung(wm):
        if hk_goi_y(COURSES[cid], ctx["dh"]) == ctx["sv"]["hoc_ky"]:
            yield ("diem", cid, "S3", 3), f"đúng lộ trình HK{ctx['sv']['hoc_ky']}"

@rule("S4", 4, "Môn là điều kiện (cứng/khuyến nghị) của môn chưa đạt khác (+2)")
def s4(wm, ctx):
    for cid in _ung(wm):
        con = [d for d in DEP.get(cid, ()) if d not in ctx["da_dat"]]
        if con:
            yield ("diem", cid, "S4", 2), "mở khóa " + ", ".join(COURSES[d]["ten"] for d in sorted(con)[:3])

@rule("S5", 4, "Môn tự chọn khớp hướng quan tâm (+2)")
def s5(wm, ctx):
    quan_tam = set(ctx["sv"].get("huong_quan_tam", []))
    for cid in _ung(wm):
        c = COURSES[cid]
        if not bat_buoc(c, ctx["dh"]) and quan_tam & set(TAGS.get(cid, [])):
            yield ("diem", cid, "S5", 2), "khớp hướng quan tâm: " + ", ".join(sorted(quan_tam & set(TAGS[cid])))

@rule("S6", 4, "Sắp ra trường mà chưa đủ 9 TC tự chọn tự do (+1)")
def s6(wm, ctx):
    tc = sum(COURSES[x]["tin_chi"] for x in ctx["da_dat"] if x in COURSES and tu_do(COURSES[x], ctx["dh"]))
    if ctx["sv"]["hoc_ky"] >= 6 and tc < 9:
        for cid in _ung(wm):
            if tu_do(COURSES[cid], ctx["dh"]):
                yield ("diem", cid, "S6", 1), f"mới có {tc:g}/9 TC tự chọn tự do"

@rule("S7", 4, "Thiếu môn nên học trước (khuyến nghị) -> trừ điểm (-3)")
def s7(wm, ctx):
    for f in facts_of(wm, "thieu_kn"):
        yield ("diem", f[1], "S7", -3), "chưa học: " + ", ".join(f[2])

# --- Tầng 5: chọn môn dưới ràng buộc tín chỉ ---------------------------------
@rule("R20", 5, "Chọn môn theo điểm ưu tiên đến khi chạm trần tín chỉ; lấp cho đủ mức tối thiểu")
def r20(wm, ctx):
    if ("chan_dang_ky",) in wm:
        return
    sv, dh = ctx["sv"], ctx["dh"]
    cap = CFG["tin_chi_toi_da_mo_rong"] if sv.get("duoc_hoc_vuot") else CFG["tin_chi_toi_da"]
    cap = min(cap, sv.get("muon_hoc_tc", cap))
    order = sorted(_ung(wm), key=lambda c: (-tong_diem(wm, c), hk_goi_y(COURSES[c], dh) or 99, c))
    chosen, total = [], 0
    soft = {f[1] for f in facts_of(wm, "thieu_kn")}  # thiếu môn nên học trước -> để dành, chỉ dùng khi cần lấp
    for cid in order:  # pha 1: môn đến hạn lộ trình (hoặc đã trễ), trừ môn thiếu kiến thức nền
        hk = hk_goi_y(COURSES[cid], dh)
        if cid not in soft and hk is not None and hk <= sv["hoc_ky"] and total + COURSES[cid]["tin_chi"] <= cap:
            chosen.append(cid); total += COURSES[cid]["tin_chi"]
            yield ("chon", cid), f"điểm ưu tiên {tong_diem(wm, cid)}; tích lũy {total:g}/{cap:g} TC"
    for cid in order:  # pha 2: lấp đủ mức tối thiểu
        if total >= CFG["tin_chi_toi_thieu"]:
            break
        hk = hk_goi_y(COURSES[cid], dh)
        if cid not in chosen and (hk is None or hk <= sv["hoc_ky"] + 1) and total + COURSES[cid]["tin_chi"] <= cap:
            chosen.append(cid); total += COURSES[cid]["tin_chi"]
            yield ("chon", cid), f"lấp đủ tối thiểu {CFG['tin_chi_toi_thieu']} TC; tích lũy {total:g}/{cap:g} TC"

# --- Tầng 6: kiểm tra kết quả ------------------------------------------------
@rule("R30", 6, "Tổng tín chỉ đề xuất thấp hơn mức tối thiểu -> cảnh báo")
def r30(wm, ctx):
    if ("chan_dang_ky",) in wm:
        return
    total = sum(COURSES[f[1]]["tin_chi"] for f in facts_of(wm, "chon"))
    if total < CFG["tin_chi_toi_thieu"]:
        yield ("canh_bao", "thieu_tin_chi", total), f"chỉ đề xuất được {total:g} TC < tối thiểu {CFG['tin_chi_toi_thieu']} TC"

# ---------------------------------------------------------------------------
# BỘ SUY DIỄN
def suy_dien(sv):
    ctx = {"sv": sv, "dh": sv["dinh_huong"], "da_dat": set(sv["da_dat"])}
    wm, trace = set(), []
    for tang in sorted({r["tang"] for r in RULES}):
        co_moi = True
        while co_moi:
            co_moi = False
            for r in (x for x in RULES if x["tang"] == tang):
                for fact, why in list(r["fn"](wm, ctx)):
                    if fact not in wm:
                        wm.add(fact); trace.append((r["id"], fact, why)); co_moi = True
    return wm, trace, ctx

# ---------------------------------------------------------------------------
def in_ket_qua(sv):
    wm, trace, ctx = suy_dien(sv)
    why = {t[1]: (t[0], t[2]) for t in trace}
    tc_dat = sum(COURSES[x]["tin_chi"] for x in sv["da_dat"] if x in COURSES)
    print("=" * 70)
    print(f"SV: {sv['ten']} | {sv['dinh_huong']} | HK{sv['hoc_ky']} | GPA {sv.get('gpa', '?')} | đã đạt {tc_dat:g}/{DATA['tong_tin_chi']} TC")
    print("=" * 70)
    for f in facts_of(wm, "canh_bao"):
        print(f"[CẢNH BÁO] {why[f][1]}  (luật {why[f][0]})")
    if ("chan_dang_ky",) in wm:
        print(f"[CHẶN] {why[('chan_dang_ky',)][1]}  (luật {why[('chan_dang_ky',)][0]})")
    chon = [t[1][1] for t in trace if t[1][0] == "chon"]  # theo thứ tự luật chọn
    if chon:
        total = sum(COURSES[c]["tin_chi"] for c in chon)
        print(f"\nĐỀ XUẤT ĐĂNG KÝ ({total:g} TC, khoảng cho phép {CFG['tin_chi_toi_thieu']}-{CFG['tin_chi_toi_da']}):")
        for i, cid in enumerate(chon, 1):
            c = COURSES[cid]
            print(f" {i}. {cid} - {c['ten']} ({c['tin_chi']:g} TC) | điểm ưu tiên {tong_diem(wm, cid)}")
            for f in sorted(facts_of(wm, "diem")):
                if f[1] == cid:
                    print(f"      {f[2]} ({f[3]:+d}): {why[f][1]}")
            print(f"      R20: {why[('chon', cid)][1]}")
    chan = sorted(facts_of(wm, "chan"))
    if chan:
        print("\nBỊ CHẶN:")
        for f in chan:
            if hk_goi_y(COURSES[f[1]], ctx["dh"]) in (None, *range(1, sv["hoc_ky"] + 2)):
                print(f" - {f[1]} {COURSES[f[1]]['ten']}: {why[f][1]}  (luật R03)")
    print()

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sv", help="khóa của sinh viên trong sinh_vien_mau.json")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    ds = json.load(open(BASE / "sinh_vien_mau.json", encoding="utf-8"))
    for k in (ds if a.all or not a.sv else [a.sv]):
        in_ket_qua(ds[k])
