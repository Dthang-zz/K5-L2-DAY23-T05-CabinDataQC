# Báo cáo cá nhân · Day 23

- MSSV: 2A202603163
- Họ và tên: Tạ Đức Thắng
- Tên nhóm: T05 (Lớp L2 · `K5-L2-DAY23-T05-CabinDataQC`)

## Phần việc và bằng chứng

- **Hoàn thiện và kiểm thử script QC (`src/kiem_cabin.py`):**
  - Triển khai đầy đủ 7 hàm bắt buộc (**TODO-1 đến TODO-7**), gỡ bỏ `hoso_thieu_phieu_co_ban` khỏi `main()`, tinh chỉnh `hoso_danh_tinh_co_ban` để không báo nhầm chữ `GPS` không kèm tọa độ (`cab_2019.mp4`), và bổ sung đủ 4 hàm tùy chọn nâng cao (`tuychon_danh_tinh_nang_cao`, `tuychon_dms_mar_kich_ban`, `tuychon_oms_nang_cao`, `tuychon_bai3_vi_tri`).
  - Kết quả tự chấm trên lô luyện `luyen/CAB-L01` bằng `src/cham_report.py`: **Recall bắt buộc 100.0% (26/26)**, **Precision bắt buộc 92.9%**, đạt **40/40 điểm script bắt buộc**, và bắt đủ **5/5** lỗi điểm cộng.
  - Chạy trên lô chấm `lo/CAB-B01` xuất `ket-qua/report_CAB-B01.csv` gồm **74 cờ** (29 Hồ sơ, 22 DMS, 23 OMS) và vượt qua toàn bộ **8/8 unit test** trong `tests/test_qc.py`.
- **Xác nhận bằng mắt và lập hồ sơ kiểm tra:**
  - Dùng `src/xem.py` (`oms`, `dms`, `ear`) kiểm chứng toàn bộ **12/12 cờ OMS mức `cao`**, 6 cờ OMS tùy chọn (`10, 15, 18, 36, 37, 39`), các cờ DMS đại diện (`cab_1001`..`cab_1008`) và các bảng hồ sơ (`manifest.csv`, `phieu_dong_y.csv`, `chia_tap.csv`, `nguoi_tham_gia.csv`).
  - Ghi nhận **32 issue** kèm 24 ảnh bằng chứng (`ket-qua/issue/`) vào `ket-qua/issue_list.csv` (`I-001`..`I-032`), kiểm tay thêm **8 ảnh OMS ngoài cờ** (`1, 5, 7, 11, 20, 24, 27, 40` gồm ca bế trẻ và khoanh tay — 0 lỗi lọt).
  - Hoàn thiện quy tắc AI 4 phần kèm kết quả thử 5 ca sai (`5/5` cờ) và 5 ca đúng (`0/5` cờ) trong `ket-qua/prompt_ai.md`, đồng thời tổng hợp Ô 4 và đề xuất quyết định **Hold** lô `CAB-B01` trong `report/team/group_report.md`.

## Điều rút ra

- **Cờ cần kiểm tay ("cờ đúng nhưng sửa khác chỗ") — ca `I-003` (`cab_1003`, frame `154-171`, `ear_vs_nhan`):** Script tính EAR theo từng clip phát hiện đoạn `eye=open` có EAR tụt xuống dưới 45% mức mở (`med L=0.210, R=0.218`). Tuy nhiên khi mở ảnh `ket-qua/issue/I-003_cab_1003_f160.png` và biểu đồ `xem_cab_1003_ear.png`, cả hai mắt thực tế đều mở rõ và `EAR matphai` vẫn ổn định quanh ~0.22; chỉ có `EAR mattrai` tụt xuống ~0.04 do **vệt lóa trắng trên tròng kính trái** kéo sập 8 điểm landmark `mattrai (14–21)`. Nếu sửa hàng loạt nhãn frame sang `eye=closed` theo cờ sẽ làm sai dữ liệu đúng; cách xử lý chuẩn là **giữ nguyên nhãn `eye=open`**, chỉ chỉnh lại tọa độ landmark Bài 3 của `mattrai`.
- **Lỗi dễ bỏ lọt nếu không kiểm chứng kỹ — ca `I-023` (ảnh OMS `36`, `ghe_tre_khong_tre`):** Trên `CAB-B01` có tới 6 ảnh chứa `child_seat` không có nhãn `person` đi kèm; khi mở cả 6 ảnh bằng `xem.py` mới phân biệt được 4 ảnh ghế thực sự trống (`10, 18, 37, 39` — hợp lệ), 1 ảnh trẻ ngồi trong ghế nhưng gán nhầm `seat` (`15`, `I-022`), và 1 ảnh có trẻ ngồi rõ trong ghế `#237` ở `S3` nhưng bị thiếu hoàn toàn box `person` (`36`, `I-023`). Ngoài ra, các lỗi định tính như độ chặt/lỏng của `bbox` hoặc sai nhãn `gaze` khi đầu không quay mạnh cũng không thể chỉ dựa vào script mà cần rà soát mẫu ngoài cờ.
