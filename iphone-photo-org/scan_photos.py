#!/usr/bin/env python3
"""
iPhone 相簿整理 — 「只讀取 + 只標記」掃描腳本

這支腳本：
  - 只『讀取』照片並產出 exif.csv 清單
  - 一張都不刪除、不搬移、不修改原圖
  - 讀不到的檔案會記在 note 欄、列入人工複核（不會被略過）

用法：
    pip install pillow pillow-heif imagehash opencv-python numpy
    python scan_photos.py [來源資料夾] [輸出csv]
    # 預設：python scan_photos.py photos exif.csv
"""

import os
import sys
import csv

import cv2
import numpy as np
import imagehash
from PIL import Image
from pillow_heif import register_heif_opener

register_heif_opener()  # iPhone 的 .heic / .heif 才開得了

# 來源資料夾與輸出檔（可由命令列覆寫）
SRC = sys.argv[1] if len(sys.argv) > 1 else "photos"
OUT = sys.argv[2] if len(sys.argv) > 2 else "exif.csv"

EXT = {".jpg", ".jpeg", ".png", ".heic", ".heif"}
# 常見截圖寬度（參考用，不同機型會不同；只是輔助判斷，不直接觸發刪除）
SHOT = {1080, 1170, 1179, 1206, 1242, 1284, 1290}

FIELDS = ["file", "date", "gps", "phash", "size", "blur", "shot", "note"]


def scan(src):
    rows = []
    read_errors = 0
    total = 0

    for f in sorted(os.listdir(src)):
        p = os.path.join(src, f)
        if os.path.splitext(f)[1].lower() not in EXT:
            continue
        total += 1
        try:
            img = Image.open(p)
            img.load()
            exif = img.getexif()
            # DateTimeOriginal(36867)住在 Exif 子 IFD(0x8769)
            sub = exif.get_ifd(0x8769)
            # GPS 資訊住在 0x8825 子 IFD
            gps = bool(exif.get_ifd(0x8825))
            gray = np.asarray(img.convert("L"))
            rows.append({
                "file": f,
                "date": sub.get(36867) or "",
                "gps": gps,
                "phash": str(imagehash.phash(img)),
                "size": os.path.getsize(p),
                # Laplacian 變異數：越低越模糊（僅供參考）
                "blur": round(cv2.Laplacian(gray, cv2.CV_64F).var()),
                "shot": img.width in SHOT,
                "note": "",
            })
        except Exception as e:
            # 讀不到不刪、人工看
            read_errors += 1
            rows.append({"file": f, "note": f"READ_ERROR:{e}"})

    return rows, total, read_errors


def main():
    if not os.path.isdir(SRC):
        sys.exit(f"找不到來源資料夾：{SRC}")

    rows, total, read_errors = scan(SRC)

    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    print(f"掃描完成：共 {total} 張，讀失敗 {read_errors} 張 → 已寫入 {OUT}")
    if read_errors:
        print("（讀失敗多半是 HEIC 套件沒裝好。把上面數字回報，我幫你查。）")
    # 這支腳本不刪除、不搬移、不修改任何檔案


if __name__ == "__main__":
    main()
