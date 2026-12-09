"""kiem_cabin.py — script QC lô cabin, Day 23 · GĐ2 (bản học viên).

Chạy:   python src/kiem_cabin.py lo/CAB-B01 --out report.csv
Chấm thử trên lô luyện:  python src/kiem_cabin.py luyen/CAB-L01 --out r.csv
                         python src/cham_report.py r.csv luyen/dap_an_CAB-L01.csv

Mỗi dòng report là MỘT CÂU HỎI cho người kiểm, chưa phải kết luận (Day 21).
Cột report: phan, doi_tuong, vi_tri, quy_tac, muc, bai, chi_tiet
  phan      : hoso | dms | oms
  doi_tuong : hoso -> tên file / consent_id / person_id / "ma_tran"
              dms  -> mã clip        oms -> image_id
  vi_tri    : dms  -> "start-end" (frame, tính cả hai đầu), để trống nếu cấp clip
              oms  -> "ann=<id>[;<id>...]"
              hoso -> tên cột liên quan: file | ghi_chu | consent_id | split; ô ma trận: "<phu_kien>|<light>"
  muc       : cao | tb | thap

Đã có sẵn (lấy từ script trong video Day 21, 22, 23):
  hoso_danh_tinh_co_ban, hoso_thieu_phieu_co_ban, dms_bang_su_kien, oms_bai1_co_ban
Phần TODO-1 … TODO-7 là phần bắt buộc của Lab. Phần TUỲ CHỌN (+) có điểm cộng.
Được nhờ trợ lý AI viết code, nhưng: quy tắc lấy từ guideline, không để AI đoán;
chạy thử trên dòng sai cố ý và dòng đúng trước khi tin; không dán ảnh mặt vào AI.
"""
import argparse, csv, json, math, os, re, statistics
from collections import Counter, defaultdict
import numpy as np
from PIL import Image, ImageDraw

from cabin_chuan import (GIA_TRI, SU_KIEN, SO_FRAME_TOI_THIEU, SKELETON, EAR_DIEM, GHE,
                         THUOC_TINH_PERSON, CAP_POSE, MOC_DAU, NGUONG_POSE_VISIBLE,
                         doc_csv, ear_mat, mar, runs, doc_coco)

FLAGS = []
def flag(phan, doi_tuong, vi_tri, quy_tac, muc, bai, chi_tiet):
    FLAGS.append(dict(phan=phan, doi_tuong=str(doi_tuong), vi_tri=vi_tri, quy_tac=quy_tac,
                      muc=muc, bai=bai, chi_tiet=chi_tiet))

def gop_frame(frames, gap=1):
    """[3,4,5,9,10] -> [[3,5],[9,10]]: gộp frame liền nhau để báo theo đoạn."""
    out = []
    for f in sorted(set(frames)):
        if out and f - out[-1][1] <= gap: out[-1][1] = f
        else: out.append([f, f])
    return out

# =====================================================================
# Nạp lô — đã viết sẵn, không cần sửa
# =====================================================================
def nap_lo(lo):
    L = {}
    hd, dd, od = (os.path.join(lo, x) for x in ("hoso", "dms", "oms"))
    L["manifest"] = doc_csv(os.path.join(hd, "manifest.csv"))
    L["nguoi"] = {r["person_id"]: r for r in doc_csv(os.path.join(hd, "nguoi_tham_gia.csv"))}
    L["phieu"] = {r["consent_id"]: r for r in doc_csv(os.path.join(hd, "phieu_dong_y.csv"))}
    L["chia_tap"] = {r["file"]: r["split"] for r in doc_csv(os.path.join(hd, "chia_tap.csv"))}
    L["kich_ban"] = {r["scenario"]: r for r in doc_csv(os.path.join(hd, "kich_ban.csv"))}
    L["muc_tieu"] = json.load(open(os.path.join(hd, "muc_tieu.json"), encoding="utf-8"))
    # DMS
    L["frames"] = defaultdict(list)                    # clip -> list dòng frames.csv (đã sắp theo frame)
    for r in doc_csv(os.path.join(dd, "frames.csv")):
        L["frames"][r["clip"]].append(r)
    for c in L["frames"]:
        L["frames"][c].sort(key=lambda r: int(r["frame"]))
    L["events"] = defaultdict(list)                    # clip -> list dòng events.csv
    for r in doc_csv(os.path.join(dd, "events.csv")):
        L["events"][r["clip"]].append(r)
    L["diem"] = defaultdict(list)                      # (clip, frame) -> list dòng face_points.csv
    with open(os.path.join(dd, "face_points.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            L["diem"][(r["clip"], int(r["frame"]))].append(r)
    # OMS
    L["coco"], L["ten_lop"] = doc_coco(os.path.join(od, "instances_default.json"))
    L["anh"] = defaultdict(list)                       # image_id -> list annotation
    for a in L["coco"]["annotations"]:
        L["anh"][a["image_id"]].append(a)
    L["pose"] = defaultdict(dict)                      # person_ann_id -> {point: dòng pose_points.csv}
    for r in doc_csv(os.path.join(od, "pose_points.csv")):
        L["pose"][int(r["person_ann_id"])][int(r["point"])] = r
    L["vung_ghe"] = json.load(open(os.path.join(od, "so_do_ghe.json"), encoding="utf-8"))["vung"]
    return L

def diem_dung_duoc(L, clip, frame):
    """dict point_id -> (x, y) cho các điểm có toạ độ và không Outside."""
    return {int(p["point_id"]): (float(p["x"]), float(p["y"]))
            for p in L["diem"][(clip, frame)] if p["x"] != "" and p["outside"] == "0"}

# =====================================================================
# ĐÃ CÓ SẴN — bản cơ bản theo video
# =====================================================================
def hoso_danh_tinh_co_ban(L):
    """Video Day 23 · chặng 2: check_danh_tinh.py (chỉ bắt GPS khi có toạ độ số)."""
    bt_ten = re.compile(r"[A-Z][a-z]+_[A-Z][a-z]+")
    bt_gps = re.compile(r"(?:GPS|gps)[^0-9\n]*-?\d+\.\d+")
    for r in L["manifest"]:
        co_ten = bool(bt_ten.search(r["file"]) or bt_ten.search(r["ghi_chu"]))
        co_gps = bool(bt_gps.search(r["file"]) or bt_gps.search(r["ghi_chu"]))
        if co_ten:
            flag("hoso", r["file"], "file+ghi_chu", "danh_tinh_ten", "cao", "Ô 2", "nghi tên thật")
        if co_gps:
            flag("hoso", r["file"], "file+ghi_chu", "danh_tinh_gps", "cao", "Ô 2", "nghi toạ độ GPS")

def hoso_thieu_phieu_co_ban(L):
    """Video: ai chưa có mã phiếu thì in THIEU PHIEU. (Bản này còn ngây thơ — xem TODO-1.)"""
    for r in L["manifest"]:
        if not r["consent_id"]:
            flag("hoso", r["file"], "consent_id", "thieu_phieu", "cao", "Ô 2", "THIEU PHIEU")

def dms_bang_su_kien(L):
    """Video Day 21 · chặng 5: check_events.py (đã sửa: nhắm mắt <= 15 frame là quá ngắn)."""
    for clip, evs in L["events"].items():
        for e in evs:
            s, t, ten = int(e["start"]), int(e["end"]), e["event"]
            if t < s:
                flag("dms", clip, f"{t}-{s}", "end_nho_hon_start", "cao", "DMS", f"dòng {e['row']}: end < start")
                continue
            if t - s + 1 < SO_FRAME_TOI_THIEU.get(ten, 1):
                flag("dms", clip, f"{s}-{t}", "su_kien_qua_ngan", "cao", "DMS", f"dòng {e['row']}: {ten} {t-s+1} frame")

def oms_bai1_co_ban(L):
    """Video Day 22 (kiem_oms.py) + Day 23 (check_oms.py đã sửa: chỉ đếm person, trừ 1 người lớn + 1 trẻ)."""
    ten = L["ten_lop"]
    for img, anns in L["anh"].items():
        ghe = defaultdict(list)
        for a in anns:
            if ten[a["category_id"]] != "person":
                continue
            at = a.get("attributes", {})
            thieu = [k for k in ("seat", "age", "belt") if not at.get(k)]
            if thieu:
                flag("oms", img, f"ann={a['id']}", "thieu_thuoc_tinh", "cao", "Bài 1", "THIEU " + ",".join(thieu))
            if at.get("age") == "child" and at.get("seat") == "S1":
                flag("oms", img, f"ann={a['id']}", "tre_ghe_lai", "cao", "Bài 1", "TRE O GHE LAI")
            if at.get("seat"):
                ghe[at["seat"]].append(a)
        for s, ps in ghe.items():
            tuoi = [p.get("attributes", {}).get("age") or "chua_gan" for p in ps]
            if len(ps) > 1 and not (len(ps) == 2 and {"adult", "child"} == set(tuoi)):
                flag("oms", img, "ann=" + ";".join(str(p["id"]) for p in ps), "trung_ghe", "cao", "Bài 1", f"ghế {s}: {tuoi}")

# =====================================================================
# TODO — BẮT BUỘC
# =====================================================================
def todo1_hoso_phieu(L):
    """TODO-1 (Ô 2). Thay hoso_thieu_phieu_co_ban bằng kiểm phiếu thật sự:
    - chỉ clip source=real mới cần phiếu (synthetic không có người thật);
    - consent_id phải có trong phieu_dong_y.csv và đúng person_id của clip;
    - phiếu hợp lệ: đủ 6 ô tick (muc_dich, du_lieu, thoi_han, rut_lai, lien_he, don_vi),
      nguoi_tick = nguoi_tham_gia (tự nguyện), trang_thai khác da_rut.
    Gợi ý: báo theo từng file của manifest, doi_tuong = tên file.
    """
    muc_phieu = ("muc_dich", "du_lieu", "thoi_han", "rut_lai", "lien_he", "don_vi")
    for r in L["manifest"]:
        if r["source"] != "real":
            continue
        cid = r["consent_id"]
        if not cid:
            flag("hoso", r["file"], "consent_id", "thieu_phieu", "cao", "Ô 2", "clip real thiếu consent_id")
            continue
        if cid not in L["phieu"]:
            flag("hoso", r["file"], "consent_id", "phieu_khong_ton_tai", "cao", "Ô 2", f"không thấy phiếu {cid}")
            continue
        p = L["phieu"][cid]
        if p["person_id"] != r["person_id"]:
            flag("hoso", r["file"], "consent_id", "phieu_sai_nguoi", "cao", "Ô 2",
                 f"phiếu {cid} của {p['person_id']} khác {r['person_id']}")
        ly_do = []
        if p["trang_thai"] == "da_rut":
            ly_do.append("trang_thai=da_rut")
        if p["nguoi_tick"] != "nguoi_tham_gia":
            ly_do.append(f"nguoi_tick={p['nguoi_tick']}")
        thieu = [c for c in muc_phieu if p[c] != "1"]
        if thieu:
            ly_do.append("thiếu " + ",".join(thieu))
        if ly_do:
            flag("hoso", r["file"], "consent_id", "phieu_khong_hop_le", "cao", "Ô 2",
                 f"phiếu {cid}: " + "; ".join(ly_do))

def todo2_hoso_chia_tap_ma_tran(L):
    """TODO-2 (Ô 1, Ô 3).
    a) chia_tap.csv: synthetic không được nằm ở test; một person_id không được có clip ở cả train và test
       (báo doi_tuong = person_id).
    b) Ma trận phủ: đếm clip THẬT theo (phu_kien của người, light). Phụ kiện lấy từ nguoi_tham_gia.csv
       qua person_id. Ô nào < muc_tieu.json["muc_tieu_moi_o"] -> flag("hoso", "ma_tran", "kinh|ham", "o_thieu", ...).
    """
    tap_cua_nguoi = defaultdict(set)
    dem_ma_tran = Counter()
    for r in L["manifest"]:
        sp = L["chia_tap"].get(r["file"], "")
        if r["source"] == "synth" and sp == "test":
            flag("hoso", r["file"], "split", "synth_trong_test", "cao", "Ô 3", "dữ liệu synthetic trong tập test")
        if r["person_id"] and sp:
            tap_cua_nguoi[r["person_id"]].add(sp)
        if r["source"] == "real":
            nguoi = L["nguoi"].get(r["person_id"])
            if nguoi:
                dem_ma_tran[(nguoi["phu_kien"], r["light"])] += 1
    for pid, taps in sorted(tap_cua_nguoi.items()):
        if {"train", "test"} <= taps:
            flag("hoso", pid, "split", "ro_ri_nguoi", "cao", "Ô 3", f"{pid} xuất hiện ở cả train và test")
    muc_tieu = L["muc_tieu"]["muc_tieu_moi_o"]
    for pk in L["muc_tieu"]["hang"]:
        for anh_sang in L["muc_tieu"]["cot"]:
            so_clip = dem_ma_tran[(pk, anh_sang)]
            if so_clip < muc_tieu:
                flag("hoso", "ma_tran", f"{pk}|{anh_sang}", "o_thieu", "tb", "Ô 1",
                     f"ô {pk} × {anh_sang}: {so_clip} clip thật < mục tiêu {muc_tieu}")

def todo3_dms_su_kien_vs_frame(L):
    """TODO-3 (DMS). Đối chiếu hai chiều giữa events.csv và nhãn từng frame:
    a) trong một sự kiện eyes_closed không được có frame eye=open; sự kiện yawn/phone phải có
       ít nhất một nửa số frame mouth=yawn / gaze=phone;
    b) đoạn eye=closed liên tục >= 16 frame, mouth=yawn >= 30, gaze=phone >= 30 mà không có
       sự kiện cùng loại phủ ít nhất một nửa -> thiếu sự kiện.
    Hàm runs() trong cabin_chuan trả về các đoạn liên tiếp.
    Sau giờ thực hành, bổ sung nhãn frame ngoài GIA_TRI và hai sự kiện cùng loại chồng nhau.
    Dùng các mã quy tắc trong bảng mã QC để report được chấm đúng loại lỗi.
    """
    for clip, frs in L["frames"].items():
        for cot, hop_le in GIA_TRI.items():
            sai = [int(r["frame"]) for r in frs if r[cot] not in hop_le]
            for s, e in gop_frame(sai):
                flag("dms", clip, f"{s}-{e}", "gia_tri_khong_hop_le", "cao", "DMS",
                     f"{cot} ngoài tập giá trị hợp lệ")

        evs = L["events"].get(clip, [])
        for e in evs:
            s, t, ten = int(e["start"]), int(e["end"]), e["event"]
            if t < s or t - s + 1 < SO_FRAME_TOI_THIEU.get(ten, 1):
                continue
            sub = [r for r in frs if s <= int(r["frame"]) <= t]
            if not sub:
                continue
            if ten == "eyes_closed":
                mo = [int(r["frame"]) for r in sub if r["eye"] == "open"]
                if mo:
                    flag("dms", clip, f"{mo[0]}-{mo[-1]}", "su_kien_vs_frame", "cao", "DMS",
                         f"dòng {e['row']}: sự kiện eyes_closed ({s}-{t}) có {len(mo)} frame eye=open")
            elif ten in ("yawn", "phone"):
                cot, gt = ("mouth", "yawn") if ten == "yawn" else ("gaze", "phone")
                khop_n = sum(1 for r in sub if r[cot] == gt)
                if khop_n * 2 < len(sub):
                    flag("dms", clip, f"{s}-{t}", "su_kien_vs_frame", "cao", "DMS",
                         f"dòng {e['row']}: {ten} chỉ có {khop_n}/{len(sub)} frame {cot}={gt}")

        for cot, gt, ten_ev in (("eye", "closed", "eyes_closed"),
                                ("mouth", "yawn", "yawn"),
                                ("gaze", "phone", "phone")):
            nguong = SO_FRAME_TOI_THIEU[ten_ev]
            for i1, i2 in runs([r[cot] == gt for r in frs]):
                if i2 - i1 + 1 < nguong:
                    continue
                rs, re_f = int(frs[i1]["frame"]), int(frs[i2]["frame"])
                do_dai = re_f - rs + 1
                co_phu = any(
                    max(0, min(re_f, max(int(e["start"]), int(e["end"])))
                        - max(rs, min(int(e["start"]), int(e["end"]))) + 1) * 2 >= do_dai
                    for e in evs if e["event"] == ten_ev
                )
                if not co_phu:
                    flag("dms", clip, f"{rs}-{re_f}", "frame_thieu_su_kien", "cao", "DMS",
                         f"đoạn {cot}={gt} ({i2 - i1 + 1} frame) thiếu sự kiện {ten_ev}")

        for ten_ev in SU_KIEN:
            cung_loai = sorted(
                ((int(e["start"]), int(e["end"]), e["row"])
                 for e in evs if e["event"] == ten_ev and int(e["start"]) <= int(e["end"])),
                key=lambda x: (x[0], x[1]),
            )
            for i in range(len(cung_loai)):
                s1, t1, r1 = cung_loai[i]
                for s2, t2, r2 in cung_loai[i + 1:]:
                    if s2 > t1:
                        break
                    flag("dms", clip, f"{s2}-{min(t1, t2)}", "chong_lan", "cao", "DMS",
                         f"hai sự kiện {ten_ev} chồng nhau (dòng {r1} và {r2})")

def todo4_dms_ear(L):
    """TODO-4 (DMS × Bài 3). EAR đối chiếu nhãn eye — NGƯỠNG THEO TỪNG CLIP.
    - EAR mỗi mắt: ear_mat(diem, "mattrai") / ear_mat(diem, "matphai") (6 trên 8 điểm, xem cabin_chuan).
    - Mức "mắt mở" của clip = trung vị EAR ở các frame eye=open của chính clip đó.
    - Cờ đoạn >= 5 frame: eye=open mà EAR < 45% mức mở (mỗi mắt xét riêng).
    Đừng dùng một ngưỡng chung 0,2 cho mọi người: thử rồi xem clip đeo kính trong lô luyện.
    Mỗi cờ là câu hỏi: nhãn sai (mắt nhắm thật) hay điểm Bài 3 sai (lóa kính)? -> mở video.
    """
    for clip, frs in L["frames"].items():
        ear_theo_f = {}
        open_trai, open_phai = [], []
        for r in frs:
            f = int(r["frame"])
            d = diem_dung_duoc(L, clip, f)
            el, er = ear_mat(d, "mattrai"), ear_mat(d, "matphai")
            ear_theo_f[f] = (el, er)
            if r["eye"] == "open":
                if el is not None:
                    open_trai.append(el)
                if er is not None:
                    open_phai.append(er)
        med_trai = statistics.median(open_trai) if open_trai else None
        med_phai = statistics.median(open_phai) if open_phai else None
        if med_trai is None and med_phai is None:
            continue
        thap = []
        for r in frs:
            if r["eye"] != "open":
                thap.append(False)
                continue
            el, er = ear_theo_f[int(r["frame"])]
            thap.append(
                (med_trai is not None and el is not None and el < 0.45 * med_trai)
                or (med_phai is not None and er is not None and er < 0.45 * med_phai)
            )
        for i1, i2 in runs(thap):
            if i2 - i1 + 1 >= 5:
                s, e = int(frs[i1]["frame"]), int(frs[i2]["frame"])
                flag("dms", clip, f"{s}-{e}", "ear_vs_nhan", "cao", "DMS × Bài 3",
                     f"eye=open nhưng EAR < 45% mức mở (med L={med_trai or 0:.3f}, R={med_phai or 0:.3f})")

def todo5_bai3_cau_truc(L):
    """TODO-5 (Bài 3, Facial Landmark 50). Với mỗi (clip, frame):
    - Point ID lặp trong group; skeleton thiếu hẳn (mọi điểm của skeleton không có dòng nào);
    - điểm vừa occluded=1 vừa outside=1;
    - trái/phải THEO ẢNH: trung bình x của mattrai (14–21) phải nhỏ hơn matphai (22–29);
      longmaytrai (0–4) nhỏ hơn longmayphai (5–9).
    Gộp các frame liền nhau bằng gop_frame() để báo theo đoạn.
    """
    trung_f, thieu_f, occ_out_f, dao_f = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
    for (clip, frame), rows in sorted(L["diem"].items()):
        by_g = defaultdict(list)
        for r in rows:
            by_g[r["group"]].append(r["point_id"])
        if any(len(pids) != len(set(pids)) for pids in by_g.values()):
            trung_f[clip].append(frame)
        if set(SKELETON) - {r["skeleton"] for r in rows}:
            thieu_f[clip].append(frame)
        if any(r["occluded"] == "1" and r["outside"] == "1" for r in rows):
            occ_out_f[clip].append(frame)
        pts = diem_dung_duoc(L, clip, frame)
        for l_sk, r_sk in (("mattrai", "matphai"), ("longmaytrai", "longmayphai")):
            lx = [pts[p][0] for p in SKELETON[l_sk] if p in pts]
            rx = [pts[p][0] for p in SKELETON[r_sk] if p in pts]
            if lx and rx and (sum(lx) / len(lx)) >= (sum(rx) / len(rx)):
                dao_f[clip].append(frame)
                break
    for quy_tac, khung, mo_ta in (
        ("trung_point_id", trung_f, "Point ID lặp trong group"),
        ("thieu_skeleton", thieu_f, "thiếu hẳn skeleton"),
        ("occ_va_out", occ_out_f, "điểm vừa occluded=1 vừa outside=1"),
        ("dao_trai_phai", dao_f, "đảo trái/phải theo ảnh"),
    ):
        for clip, fs in khung.items():
            for s, e in gop_frame(fs):
                flag("dms", clip, f"{s}-{e}", quy_tac, "cao", "Bài 3", mo_ta)

def _ve_mat_na(w, h, segs):
    im = Image.new("L", (w, h), 0)
    dr = ImageDraw.Draw(im)
    for poly in segs:
        if len(poly) >= 6:
            dr.polygon([(poly[i], poly[i + 1]) for i in range(0, len(poly), 2)], fill=1)
    return np.array(im, dtype=bool)

def todo6_bai2_mat_na(L):
    """TODO-6 (Bài 2, mặt nạ dây an toàn; category 'seatbelt', attributes part/seat).
    - person belt=fastened mà ghế đó không có mặt nạ part=diagonal;
    - cổ tay (pose 10, 11) Visible nằm trong mặt nạ dây chéo -> mặt nạ phủ tay (chỉ tô pixel nhìn thấy);
    - hai mặt nạ trùng nhau > 30% diện tích mặt nạ nhỏ hơn.
    Gợi ý: vẽ polygon ra ảnh nhị phân bằng PIL.ImageDraw.polygon rồi so pixel (numpy).
    """
    kich_thuoc = {i["id"]: (i["width"], i["height"]) for i in L["coco"]["images"]}
    ten = L["ten_lop"]
    for img_id, anns in sorted(L["anh"].items()):
        w, h = kich_thuoc[img_id]
        persons = [a for a in anns if ten[a["category_id"]] == "person"]
        seatbelts = [(a, _ve_mat_na(w, h, a.get("segmentation", [])))
                     for a in anns if ten[a["category_id"]] == "seatbelt"]
        diag_sbs = [(a, m) for a, m in seatbelts if a.get("attributes", {}).get("part") == "diagonal"]
        diag_seats = {a.get("attributes", {}).get("seat") for a, _ in diag_sbs}
        for p in persons:
            at = p.get("attributes", {})
            if at.get("belt") == "fastened" and at.get("seat") not in diag_seats:
                flag("oms", img_id, f"ann={p['id']}", "thieu_mat_na", "cao", "Bài 2",
                     f"ghế {at.get('seat')} belt=fastened nhưng thiếu mặt nạ diagonal")
            pose = L["pose"].get(p["id"], {})
            co_tay = []
            for pt in (10, 11):
                r = pose.get(pt)
                if r and r["x"] != "" and r["occluded"] == "0" and r["outside"] == "0":
                    px, py = int(round(float(r["x"]))), int(round(float(r["y"])))
                    if 0 <= px < w and 0 <= py < h:
                        co_tay.append((pt, px, py))
            for sb, m in diag_sbs:
                hit = [pt for pt, px, py in co_tay if m[py, px]]
                if hit:
                    flag("oms", img_id, f"ann={sb['id']};{p['id']}", "mat_na_phu_tay", "cao", "Bài 2",
                         f"mặt nạ diagonal phủ cổ tay {hit} của ann={p['id']}")
        for i in range(len(seatbelts)):
            sb1, m1 = seatbelts[i]
            a1 = int(m1.sum())
            for j in range(i + 1, len(seatbelts)):
                sb2, m2 = seatbelts[j]
                nho = min(a1, int(m2.sum()))
                if nho > 0:
                    giao = int((m1 & m2).sum())
                    if giao > 0.30 * nho:
                        flag("oms", img_id, f"ann={sb1['id']};{sb2['id']}", "mat_na_trung", "cao", "Bài 2",
                             f"hai mặt nạ chồng nhau {giao / nho:.1%} (>30%)")

def todo7_bai4_pose(L):
    """TODO-7 (Bài 4, pose 17 điểm, L = trái ảnh = số lẻ).
    - person không có skeleton nào;
    - điểm vừa occluded=1 vừa outside=1;
    - dưới 6 điểm Visible mà scope khác UNCERTAIN_SCOPE (khi còn mốc đầu 1–5);
    - L/R theo ảnh: x(7) < x(6) và x(13) < x(12). KHÔNG kiểm cổ tay: khoanh tay là hợp lệ.
    """
    ten = L["ten_lop"]
    for img_id, anns in sorted(L["anh"].items()):
        for p in anns:
            if ten[p["category_id"]] != "person":
                continue
            pid = p["id"]
            pose = L["pose"].get(pid)
            if not pose:
                flag("oms", img_id, f"ann={pid}", "thieu_pose", "cao", "Bài 4", "person thiếu pose skeleton")
                continue
            if any(r["occluded"] == "1" and r["outside"] == "1" for r in pose.values()):
                flag("oms", img_id, f"ann={pid}", "pose_occ_out", "cao", "Bài 4",
                     "điểm pose vừa occluded=1 vừa outside=1")
            vis = [pt for pt, r in pose.items()
                   if r["x"] != "" and r["occluded"] == "0" and r["outside"] == "0"]
            co_dau = any(pt in vis for pt in MOC_DAU)
            scopes = {r["scope"] for r in pose.values() if r["scope"]}
            if len(vis) < NGUONG_POSE_VISIBLE and co_dau and "UNCERTAIN_SCOPE" not in scopes:
                flag("oms", img_id, f"ann={pid}", "pose_thieu_scope", "cao", "Bài 4",
                     f"chỉ {len(vis)}/17 điểm Visible nhưng thiếu UNCERTAIN_SCOPE")
            def _x(pt):
                r = pose.get(pt)
                return float(r["x"]) if r and r["x"] != "" and r["outside"] == "0" else None
            loi_lr = []
            x6, x7 = _x(6), _x(7)
            if x6 is not None and x7 is not None and x7 >= x6:
                loi_lr.append(f"vai x(7)={x7:.1f}>=x(6)={x6:.1f}")
            x12, x13 = _x(12), _x(13)
            if x12 is not None and x13 is not None and x13 >= x12:
                loi_lr.append(f"hông x(13)={x13:.1f}>=x(12)={x12:.1f}")
            if loi_lr:
                flag("oms", img_id, f"ann={pid}", "pose_dao_lr", "cao", "Bài 4", "; ".join(loi_lr))

# =====================================================================
# TUỲ CHỌN (+)
# =====================================================================
def tuychon_danh_tinh_nang_cao(L):
    """(+) Bắt cả 'tran.thi.binh_...' (họ phổ biến, chữ thường), toạ độ không có chữ GPS,
    biển số kiểu 30A-512.34. Và đừng cờ 'GPS tắt' — không có toạ độ thì không lộ vị trí."""
    ho = r"(?:nguyen|tran|le|pham|hoang|huynh|phan|vu|vo|dang|bui|do|ho|ngo|duong|ly)"
    bt_ten_nc = re.compile(rf"(?<![a-z0-9]){ho}(?:\.[a-z]+){{2,}}")
    bt_toa_do = re.compile(r"-?\d{1,3}\.\d{3,}\s*,\s*-?\d{1,3}\.\d{3,}")
    bt_bien = re.compile(r"\b\d{2}[A-Z]{1,2}-\d{3,5}(?:\.\d{2})?\b")
    for r in L["manifest"]:
        txt = r["file"] + " " + r["ghi_chu"]
        if bt_ten_nc.search(txt):
            flag("hoso", r["file"], "file+ghi_chu", "danh_tinh_ten_nang_cao", "cao", "Ô 2 (+)",
                 "nghi tên họ chữ thường")
        if bt_toa_do.search(txt) and not re.search(r"gps", txt, re.I):
            flag("hoso", r["file"], "file+ghi_chu", "danh_tinh_gps_nang_cao", "cao", "Ô 2 (+)",
                 "nghi toạ độ không kèm chữ GPS")
        if bt_bien.search(txt):
            flag("hoso", r["file"], "file+ghi_chu", "danh_tinh_bien_so", "cao", "Ô 2 (+)",
                 "nghi biển số xe trong ghi chú")

def tuychon_dms_mar_kich_ban(L):
    """(+) MAR (môi trong 42/46, 44/48) cao >= 10 frame mà mouth không phải yawn; số sự kiện
    theo kich_ban.csv (cột su_kien_ky_vong) khác số sự kiện đã gán -> cờ cấp clip (vi_tri trống)."""
    man = {os.path.splitext(r["file"])[0]: r for r in L["manifest"]}
    for clip, frs in L["frames"].items():
        cao = []
        for r in frs:
            m = mar(diem_dung_duoc(L, clip, int(r["frame"])))
            cao.append(r["mouth"] != "yawn" and m is not None and m > 0.50)
        for i1, i2 in runs(cao):
            if i2 - i1 + 1 >= 10:
                s, e = int(frs[i1]["frame"]), int(frs[i2]["frame"])
                flag("dms", clip, f"{s}-{e}", "mar_vs_nhan", "tb", "DMS (+)",
                     f"MAR > 0.50 trong {i2 - i1 + 1} frame nhưng mouth != yawn")
        row_m = man.get(clip)
        if not row_m:
            continue
        kb = L["kich_ban"].get(row_m["scenario"], {})
        ky_vong_raw = kb.get("su_kien_ky_vong", "-")
        ky_vong = Counter()
        if ky_vong_raw and ky_vong_raw != "-":
            for muc in ky_vong_raw.split(";"):
                k, v = muc.split("=")
                ky_vong[k.strip()] = int(v.strip())
        thuc_te = Counter(e["event"] for e in L["events"].get(clip, []))
        if thuc_te != ky_vong:
            flag("dms", clip, "", "lech_kich_ban", "tb", "DMS (+)",
                 f"kịch bản {row_m['scenario']} kỳ vọng {dict(ky_vong)}, thực tế {dict(thuc_te)}")

def tuychon_oms_nang_cao(L):
    """(+) seat theo hông (trung điểm pose 12–13 nằm trong vùng ghế nào, so_do_ghe.json);
    belt=fastened mà hai vai không Visible; person nằm trong box child_seat nhưng khác seat;
    child_seat không có trẻ -> ứng viên 'ghế trống hay thiếu nhãn trẻ' (mức thấp, phải mở ảnh)."""
    ten = L["ten_lop"]
    vung = L["vung_ghe"]
    for img_id, anns in sorted(L["anh"].items()):
        persons = [a for a in anns if ten[a["category_id"]] == "person"]
        cseats = [a for a in anns if ten[a["category_id"]] == "child_seat"]
        for p in persons:
            at = p.get("attributes", {})
            pid, pseat = p["id"], at.get("seat")
            pose = L["pose"].get(pid, {})
            p12, p13 = pose.get(12), pose.get(13)
            if p12 and p13 and p12["x"] != "" and p13["x"] != "" and p12["outside"] == "0" and p13["outside"] == "0":
                hx = (float(p12["x"]) + float(p13["x"])) / 2
                hy = (float(p12["y"]) + float(p13["y"])) / 2
                ghe_hong = [s for s, b in vung.items() if b[0] <= hx <= b[2] and b[1] <= hy <= b[3]]
                if ghe_hong and pseat not in ghe_hong:
                    flag("oms", img_id, f"ann={pid}", "seat_theo_hong", "tb", "Bài 1 × Bài 4 (+)",
                         f"seat={pseat} nhưng hông ở {ghe_hong[0]}")
            if at.get("belt") == "fastened" and pose:
                vis_vai = any(
                    pose.get(pt) and pose[pt]["x"] != "" and pose[pt]["occluded"] == "0" and pose[pt]["outside"] == "0"
                    for pt in (6, 7)
                )
                if not vis_vai:
                    flag("oms", img_id, f"ann={pid}", "belt_khong_can_cu", "tb", "Bài 1 (+)",
                         "belt=fastened nhưng cả hai vai (6, 7) không Visible")
            px, py, pw, ph = p["bbox"]
            pcx, pcy = px + pw / 2, py + ph / 2
            for cs in cseats:
                cx, cy, cw, ch = cs["bbox"]
                cseat = cs.get("attributes", {}).get("seat")
                if cx <= pcx <= cx + cw and cy <= pcy <= cy + ch and pseat != cseat:
                    flag("oms", img_id, f"ann={pid};{cs['id']}", "ghe_tre_lech", "tb", "Bài 1 (+)",
                         f"person ở trong child_seat ({cseat}) nhưng gán seat={pseat}")
        for cs in cseats:
            cseat = cs.get("attributes", {}).get("seat")
            co_tre = any(
                p.get("attributes", {}).get("age") == "child" and p.get("attributes", {}).get("seat") == cseat
                for p in persons
            )
            if not co_tre:
                flag("oms", img_id, f"ann={cs['id']}", "ghe_tre_khong_tre", "thap", "Bài 1 (+)",
                     f"child_seat ở {cseat} không có person child cùng seat (trống hay thiếu nhãn?)")

def tuychon_bai3_vi_tri(L):
    """(+) điểm ngoài hộp mặt; skeleton nhảy > 10% bề rộng mặt giữa hai frame;
    thứ tự dọc mắt < mũi < miệng (mức thấp: mặt ngửa với camera táp-lô là hợp lệ)."""
    ngoai_f, nhay_f, doc_f = defaultdict(list), defaultdict(list), defaultdict(list)
    for clip, frs in L["frames"].items():
        prev_in = None
        prev_dao = False
        for r in frs:
            f = int(r["frame"])
            x1, y1, x2, y2 = float(r["face_x1"]), float(r["face_y1"]), float(r["face_x2"]), float(r["face_y2"])
            fw = x2 - x1
            pts = diem_dung_duoc(L, clip, f)
            trong = {p: xy for p, xy in pts.items() if x1 <= xy[0] <= x2 and y1 <= xy[1] <= y2}
            if len(trong) < len(pts):
                ngoai_f[clip].append(f)
            dao_lr = any(
                (lx := [pts[p][0] for p in SKELETON[l_sk] if p in pts])
                and (rx := [pts[p][0] for p in SKELETON[r_sk] if p in pts])
                and (sum(lx) / len(lx)) >= (sum(rx) / len(rx))
                for l_sk, r_sk in (("mattrai", "matphai"), ("longmaytrai", "longmayphai"))
            )
            if prev_in is not None and fw > 0 and not dao_lr and not prev_dao:
                for ps in SKELETON.values():
                    chung = [p for p in ps if p in trong and p in prev_in]
                    if chung:
                        cx1 = sum(prev_in[p][0] for p in chung) / len(chung)
                        cy1 = sum(prev_in[p][1] for p in chung) / len(chung)
                        cx2 = sum(trong[p][0] for p in chung) / len(chung)
                        cy2 = sum(trong[p][1] for p in chung) / len(chung)
                        if math.hypot(cx2 - cx1, cy2 - cy1) > 0.10 * fw:
                            nhay_f[clip].append(f)
                            break
            ymat = [pts[p][1] for p in SKELETON["mattrai"] + SKELETON["matphai"] if p in pts]
            ymui = [pts[p][1] for p in SKELETON["songmui"] if p in pts]
            ymieng = [pts[p][1] for p in SKELETON["moingoai"] + SKELETON["moitrong"] if p in pts]
            if ymat and ymui and ymieng:
                if not ((sum(ymat) / len(ymat)) < (sum(ymui) / len(ymui)) < (sum(ymieng) / len(ymieng))):
                    doc_f[clip].append(f)
            prev_in, prev_dao = trong, dao_lr
    for quy_tac, khung, muc, mo_ta in (
        ("diem_ngoai_hop", ngoai_f, "cao", "điểm landmark nằm ngoài hộp mặt"),
        ("nhay_diem", nhay_f, "tb", "skeleton nhảy > 10% bề rộng mặt"),
        ("thu_tu_doc", doc_f, "thap", "thứ tự dọc mắt < mũi < miệng bị đảo (xem tư thế đầu)"),
    ):
        for clip, fs in khung.items():
            for s, e in gop_frame(fs):
                flag("dms", clip, f"{s}-{e}", quy_tac, muc, "Bài 3 (+)", mo_ta)

# =====================================================================
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lo"); ap.add_argument("--out", default="report.csv")
    a = ap.parse_args()
    L = nap_lo(a.lo)
    for fn in (hoso_danh_tinh_co_ban, dms_bang_su_kien, oms_bai1_co_ban,
               todo1_hoso_phieu, todo2_hoso_chia_tap_ma_tran, todo3_dms_su_kien_vs_frame, todo4_dms_ear,
               todo5_bai3_cau_truc, todo6_bai2_mat_na, todo7_bai4_pose,
               tuychon_danh_tinh_nang_cao, tuychon_dms_mar_kich_ban, tuychon_oms_nang_cao, tuychon_bai3_vi_tri):
        fn(L)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["phan", "doi_tuong", "vi_tri", "quy_tac", "muc", "bai", "chi_tiet"])
        w.writeheader(); w.writerows(FLAGS)
    c = Counter((x["phan"], x["quy_tac"]) for x in FLAGS)
    print(f"{len(FLAGS)} cờ -> {a.out}")
    for (p, q), n in sorted(c.items()):
        print(f"  {p:5s} {q:22s} {n}")

if __name__ == "__main__":
    main()
