# -*- coding: utf-8 -*-
"""Giao diện web (Flask) cho hệ chuyên gia tư vấn đăng ký học phần.

File này CHỈ làm giao diện: gọi main.suy_dien() rồi đổ kết quả ra HTML.
Mọi luật/suy diễn vẫn nằm hoàn toàn trong main.py (không sửa gì ở đó).

Chạy:  python app.py   ->  mở http://127.0.0.1:5000
"""
import json
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort

import main as es

app = Flask(__name__)
app.secret_key = "doan-he-chuyen-gia-ai"  # chỉ để dùng session khi chạy demo

SAMPLES = json.load(open(es.BASE / "sinh_vien_mau.json", encoding="utf-8"))
DEFAULT_KEY = "sv2"

DINH_HUONG = {"HTTM": "Hệ thống thông minh", "PTDL": "Phân tích dữ liệu"}
HUONG_QUAN_TAM = {
    "thi_giac": "Thị giác máy tính", "nlp": "Xử lý ngôn ngữ tự nhiên", "robot": "Robot",
    "hoc_tang_cuong": "Học tăng cường", "khuyen_nghi": "Hệ khuyến nghị",
    "du_lieu": "Khai phá dữ liệu", "he_thong_thong_minh": "Hệ chuyên gia & Tri thức",
}

# Nhãn hiển thị cho trạng thái môn (chỉ là giao diện)
STATUS = {
    "de_xuat":  ("Được đề xuất", "auto_awesome", "bg-teal-container text-on-teal-container"),
    "du_dk":    ("Đủ điều kiện", "check_circle", "bg-primary-container text-on-primary-container"),
    "canh_bao": ("Cảnh báo môn nên học trước", "warning", "bg-warning-container text-on-warning-container"),
    "chan":     ("Bị chặn – chưa đạt môn học trước", "block", "bg-error-container text-on-error-container"),
    "dat":      ("Đã đạt", "done_all", "bg-neutral-container text-on-neutral-container"),
    "ngoai":    ("Ngoài định hướng", "do_not_disturb_on", "bg-neutral-container text-on-neutral-container"),
}

# Mô tả luật để HIỂN THỊ (đối chiếu với code trong main.py). Không dùng để suy diễn.
# kind: hard = luật cứng (CTĐT/quy chế) | soft = luật mềm (khuyến nghị của nhóm)
RULE_DOC = {
    "W1": dict(stage=1, kind="hard", ten="Điểm vắng vượt ngưỡng",
               if_="Điểm vắng = 1 × (vắng không phép) + 0,5 × (vắng có phép) > ngưỡng cảnh báo.",
               then="Sinh ra cảnh báo học vụ 'vắng'.",
               explain="Quy chế đào tạo: vắng nhiều bị cảnh báo. Ngưỡng và cách tính là tham số tạm trong config.json."),
    "W2": dict(stage=1, kind="hard", ten="Chưa đóng học phí đúng hạn",
               if_="Sinh viên chưa đóng học phí đúng thời hạn.",
               then="Cảnh báo học phí và chặn đăng ký học phần (nếu bật trong config.json).",
               explain="Nợ học phí thì chưa được đăng ký, nên hệ thống dừng đề xuất môn."),
    "R01": dict(stage=2, kind="hard", ten="Môn đã đạt",
                if_="Học phần nằm trong danh sách môn sinh viên đã đạt.",
                then="Loại khỏi tập môn xét đăng ký.",
                explain="Không đăng ký lại môn đã đạt."),
    "R02": dict(stage=2, kind="hard", ten="Môn ngoài định hướng",
                if_="Học phần không có vai trò trong định hướng của sinh viên (HTTM / PTDL).",
                then="Loại khỏi tập môn xét đăng ký.",
                explain="Mỗi định hướng có tập môn riêng theo CTĐT."),
    "R03": dict(stage=3, kind="hard", ten="Chưa đạt môn học trước / tiên quyết",
                if_="Học phần có môn học trước hoặc tiên quyết (theo CTĐT) mà sinh viên chưa đạt.",
                then="CHẶN: không được đăng ký học phần này.",
                explain="Ràng buộc cứng của CTĐT, không thể bỏ qua."),
    "R04": dict(stage=3, kind="hard", ten="Môn đủ điều kiện",
                if_="Học phần không bị loại (R01, R02) và không bị chặn (R03).",
                then="Đưa vào tập ứng viên (đủ điều kiện đăng ký).",
                explain="Chỉ những môn ứng viên mới được chấm điểm ưu tiên."),
    "R05": dict(stage=3, kind="soft", ten="Thiếu môn nên học trước",
                if_="Môn là ứng viên nhưng chưa đạt các môn 'nên học trước' (khuyến nghị của nhóm).",
                then="Cảnh báo mềm (không chặn), sẽ bị trừ điểm ở S7.",
                explain="Ví dụ nên học Học máy trước Học sâu. Đây là tri thức nhóm tự xây, cần xác nhận với giảng viên."),
    "S1": dict(stage=4, kind="soft", ten="Môn bắt buộc từng rớt", pts="+5",
               if_="Ứng viên là môn bắt buộc và nằm trong danh sách môn đã rớt.",
               then="Cộng 5 điểm ưu tiên.", explain="Ưu tiên học lại môn bắt buộc đã rớt."),
    "S2": dict(stage=4, kind="soft", ten="Chậm tiến độ lộ trình", pts="+4",
               if_="Môn bắt buộc có học kỳ gợi ý nhỏ hơn học kỳ hiện tại.",
               then="Cộng 4 điểm ưu tiên.", explain="Đã quá học kỳ trong lộ trình mà chưa học."),
    "S3": dict(stage=4, kind="soft", ten="Đúng học kỳ lộ trình", pts="+3",
               if_="Học kỳ gợi ý của môn bằng học kỳ hiện tại.",
               then="Cộng 3 điểm ưu tiên.", explain="Môn đến hạn theo lộ trình."),
    "S4": dict(stage=4, kind="soft", ten="Mở khóa môn phía sau", pts="+2",
               if_="Môn là điều kiện (cứng hoặc khuyến nghị) của môn khác chưa đạt.",
               then="Cộng 2 điểm ưu tiên.", explain="Học sớm để không nghẽn các môn sau."),
    "S5": dict(stage=4, kind="soft", ten="Khớp hướng quan tâm", pts="+2",
               if_="Môn tự chọn có nhãn trùng với hướng quan tâm của sinh viên.",
               then="Cộng 2 điểm ưu tiên.", explain="Ưu tiên tự chọn đúng sở thích."),
    "S6": dict(stage=4, kind="soft", ten="Thiếu tín chỉ tự chọn tự do", pts="+1",
               if_="Từ học kỳ 6 trở đi mà chưa đủ 9 TC tự chọn tự do; môn là tự chọn tự do.",
               then="Cộng 1 điểm ưu tiên.", explain="Sắp ra trường nên cần gom đủ 9 TC."),
    "S7": dict(stage=4, kind="soft", ten="Thiếu môn nên học trước", pts="−3",
               if_="Có cảnh báo mềm từ R05 cho môn này.",
               then="Trừ 3 điểm ưu tiên.", explain="Học khi thiếu kiến thức nền thì nên để sau."),
    "R20": dict(stage=5, kind="hard", ten="Chọn môn theo trần tín chỉ",
                if_="Có danh sách ứng viên đã chấm điểm và không bị chặn đăng ký.",
                then="Chọn theo điểm giảm dần đến khi chạm trần tín chỉ; lấp thêm cho đủ mức tối thiểu.",
                explain="Trần/tối thiểu tín chỉ là quy chế (tham số tạm). Thứ tự chọn dựa trên điểm ưu tiên."),
    "R30": dict(stage=5, kind="hard", ten="Tổng tín chỉ dưới mức tối thiểu",
                if_="Tổng tín chỉ đề xuất < mức tối thiểu.",
                then="Cảnh báo thiếu tín chỉ.", explain="Kiểm tra kết quả cuối cùng."),
}
STAGES = {
    1: ("Cảnh báo", "W1–W2"), 2: ("Loại trừ ban đầu", "R01–R02"), 3: ("Lọc điều kiện", "R03–R05"),
    4: ("Chấm điểm ưu tiên", "S1–S7"), 5: ("Ràng buộc tín chỉ", "R20, R30"),
}


# ---------------------------------------------------------------------------
def current_student():
    if session.get("custom"):
        return session["custom"], "custom"
    key = session.get("sv_key", DEFAULT_KEY)
    if key not in SAMPLES:
        key = DEFAULT_KEY
    return SAMPLES[key], key


def tin_chi_toi_da(sv):
    cap = es.CFG["tin_chi_toi_da_mo_rong"] if sv.get("duoc_hoc_vuot") else es.CFG["tin_chi_toi_da"]
    return min(cap, sv.get("muon_hoc_tc", cap))


def analyze(sv):
    wm, trace, ctx = es.suy_dien(sv)
    dh = ctx["dh"]
    cid_kinds = {"diem", "chan", "thieu_kn", "chon", "loai", "ung_vien"}
    reasons = {}
    for rid, fact, why in trace:
        if fact[0] in cid_kinds:
            r = {"rule": rid, "text": why, "delta": fact[3] if fact[0] == "diem" else None}
            reasons.setdefault(fact[1], []).append(r)

    chon_order = [t[1][1] for t in trace if t[1][0] == "chon"]
    chosen = set(chon_order)
    blocked = {f[1] for f in es.facts_of(wm, "chan")}
    soft = {f[1] for f in es.facts_of(wm, "thieu_kn")}
    loai = {f[1]: f[2] for f in es.facts_of(wm, "loai")}
    hk = sv["hoc_ky"]

    courses = []
    for cid, c in es.COURSES.items():
        role = es.vai_tro(c, dh)
        if loai.get(cid) == "da_dat":
            st = "dat"
        elif loai.get(cid) == "ngoai_dinh_huong":
            st = "ngoai"
        elif cid in blocked:
            st = "chan"
        elif cid in chosen:
            st = "de_xuat"
        elif cid in soft:
            st = "canh_bao"
        else:
            st = "du_dk"
        hk_goi_y = es.hk_goi_y(c, dh)
        courses.append(dict(
            id=cid, ten=c["ten"], tc=c["tin_chi"], lt=c.get("ly_thuyet"), th=c.get("thuc_hanh"),
            status=st, score=es.tong_diem(wm, cid), reasons=reasons.get(cid, []),
            nhom=role["nhom"] if role else "—", loai=("Bắt buộc" if es.bat_buoc(c, dh) else "Tự chọn") if role else "—",
            hk=hk_goi_y, has_soft=cid in soft,
            hoc_truoc=[p for p in c["hoc_truoc"] + c["tien_quyet"]],
            nen_truoc=es.KHUYEN_NGHI.get(cid, []),
            # môn bị chặn chỉ đáng quan tâm khi gần tới học kỳ (giống cách main.py in kết quả)
            relevant=(st in ("de_xuat", "canh_bao", "du_dk")) or
                     (st == "chan" and (hk_goi_y is None or hk_goi_y <= hk + 1)),
            order=chon_order.index(cid) if cid in chosen else 999,
        ))
    by_id = {c["id"]: c for c in courses}
    rank = {"de_xuat": 0, "canh_bao": 1, "du_dk": 1, "chan": 2}
    suggest = sorted([c for c in courses if c["relevant"]],
                     key=lambda c: (rank[c["status"]], c["order"], -c["score"], c["id"]))

    fired = {}
    for rid, fact, why in trace:
        fired.setdefault(rid, []).append(why if fact[0] not in cid_kinds else
                                         f"{fact[1]} – {es.COURSES[fact[1]]['ten']}: {why}")
    warnings = [why for rid, fact, why in trace if fact[0] == "canh_bao"]
    if ("chan_dang_ky",) in wm:
        warnings.append("Đang bị chặn đăng ký học phần.")
    tc_dat = sum(es.COURSES[x]["tin_chi"] for x in sv["da_dat"] if x in es.COURSES)
    tc_de_xuat = sum(by_id[c]["tc"] for c in chosen)
    return dict(
        sv=sv, dh=dh, courses=courses, by_id=by_id, suggest=suggest, fired=fired, warnings=warnings,
        trace=trace, tc_dat=tc_dat, tc_tong=es.DATA["tong_tin_chi"], tc_de_xuat=tc_de_xuat,
        tc_min=es.CFG["tin_chi_toi_thieu"], tc_max=tin_chi_toi_da(sv),
        blocked_all=("chan_dang_ky",) in wm,
    )


app.jinja_env.globals.update(STATUS=STATUS, RULE_DOC=RULE_DOC, STAGES=STAGES, HUONG=HUONG_QUAN_TAM,
                             DINH_HUONG=DINH_HUONG, CFG=es.CFG)


@app.context_processor
def inject():
    sv, key = current_student()
    return dict(sv=sv, sv_key=key, samples=SAMPLES, a=analyze(sv), STATUS=STATUS, DINH_HUONG=DINH_HUONG,
                RULE_DOC=RULE_DOC, STAGES=STAGES, HUONG=HUONG_QUAN_TAM, CFG=es.CFG,
                active=request.endpoint)


# ---------------------------------------------------------------------------
@app.route("/")
def dashboard():
    return render_template("dashboard.html")


@app.route("/goi-y")
def recommend():
    return render_template("recommend.html")


@app.route("/danh-muc")
def catalog():
    groups = sorted({r["nhom"] for c in es.COURSES.values() for r in c["vai_tro"].values()})
    return render_template("catalog.html", groups=groups, names={k: v["ten"] for k, v in es.COURSES.items()})


@app.route("/suy-dien")
def inference():
    return render_template("inference.html")


@app.route("/sinh-vien", methods=["GET", "POST"])
def student():
    if request.method == "POST":
        f = request.form
        da_dat, rot = [], []
        for cid in es.COURSES:
            v = f.get("st_" + cid)
            if v == "dat":
                da_dat.append(cid)
            elif v == "rot":
                rot.append(cid)
        # giữ lại mã môn lạ (nếu có) trong hồ sơ gốc để không làm mất dữ liệu
        sv0, _ = current_student()
        da_dat += [x for x in sv0["da_dat"] if x not in es.COURSES]
        sv = {
            "ten": f.get("ten") or "Sinh viên",
            "dinh_huong": f.get("dinh_huong", "HTTM"),
            "hoc_ky": int(f.get("hoc_ky") or 1),
            "gpa": float(f.get("gpa") or 0),
            "da_dat": da_dat, "rot": rot,
            "huong_quan_tam": f.getlist("huong_quan_tam"),
            "muon_hoc_tc": int(f.get("muon_hoc_tc") or es.CFG["tin_chi_toi_da"]),
            "vang_khong_phep": float(f.get("vang_khong_phep") or 0),
            "vang_co_phep": float(f.get("vang_co_phep") or 0),
            "dong_hoc_phi_dung_han": f.get("dong_hoc_phi_dung_han") == "on",
            "duoc_hoc_vuot": f.get("duoc_hoc_vuot") == "on",
        }
        session["custom"] = sv
        flash(f"Đã chạy suy diễn cho {sv['ten']}")
        return redirect(url_for("dashboard"))
    return render_template("student.html", all_courses=list(es.COURSES.values()))


@app.route("/chon/<key>")
def choose(key):
    if key not in SAMPLES:
        abort(404)
    session.pop("custom", None)
    session["sv_key"] = key
    flash("Đã chuyển hồ sơ: " + SAMPLES[key]["ten"])
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/dat-lai")
def reset():
    session.clear()
    flash("Đã đặt lại về sinh viên mẫu")
    return redirect(url_for("student"))


if __name__ == "__main__":
    app.run(debug=True)
