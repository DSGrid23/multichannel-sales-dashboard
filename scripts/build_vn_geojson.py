"""
Tạo file bản đồ data/master/vn_provinces_34.geojson (đã rút gọn cho web) từ dữ liệu gốc.

Nguồn: https://github.com/nguyenduy1133/Free-GIS-Data
       thư mục "Vietnam Administrative Divisions (Post-2025)", file Provinces.geojson
       (34 tỉnh/thành từ 2025, gồm quần đảo Hoàng Sa và Trường Sa)

Xử lý:
  - Rút gọn đường biên (sai số ~1 km) và làm tròn tọa độ để file nhẹ (~180 KB thay vì ~16 MB)
  - Bản gốc ghi nhầm tên đơn vị mã 31 thành "Lạng Sơn" (trùng tên); vị trí thực tế là Đồng Tháp → sửa nhãn
  - Chỉ giữ thuộc tính name (khớp data/master/provinces.csv) và code

Chạy:  pip install shapely
       python scripts/build_vn_geojson.py "<đường dẫn tới Provinces.geojson gốc>"
"""
import json
import sys
from pathlib import Path

from shapely.geometry import mapping, shape

OUT = Path(__file__).resolve().parents[1] / "data" / "master" / "vn_provinces_34.geojson"


def round_coords(obj, nd=3):
    if isinstance(obj, (list, tuple)):
        if obj and isinstance(obj[0], (int, float)):
            return [round(obj[0], nd), round(obj[1], nd)]
        return [round_coords(o, nd) for o in obj]
    return obj


def main(src: str) -> None:
    data = json.loads(Path(src).read_text(encoding="utf-8"))
    features = []
    for f in data["features"]:
        props = f["properties"]
        name = "Đồng Tháp" if props["Ma"] == "31" else props["TinhThanh"]
        geom = mapping(shape(f["geometry"]).buffer(0).simplify(0.012, preserve_topology=True))
        features.append({"type": "Feature", "properties": {"name": name, "code": props["Ma"]},
                         "geometry": {"type": geom["type"], "coordinates": round_coords(geom["coordinates"])}})
    features.sort(key=lambda x: x["properties"]["name"])
    assert len({x["properties"]["name"] for x in features}) == 34, "Phải có đúng 34 tỉnh/thành khác tên"
    OUT.write_text(json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False,
                              separators=(",", ":")), encoding="utf-8")
    print(f"Đã ghi {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main(sys.argv[1])
