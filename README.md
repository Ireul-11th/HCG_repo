# Giao diện hệ chuyên gia ĐKHP

```
pip install -r requirements.txt
python app.py        # mở http://127.0.0.1:5000
```
- `main.py` : bộ suy diễn (giữ nguyên, vẫn chạy được bằng `python main.py --all`)
- `app.py`  : Flask, chỉ gọi `main.suy_dien()` và đổ kết quả ra giao diện
- `templates/`, `static/` : giao diện (Tailwind CDN nên cần internet khi demo)
