# Dán vào công cụ build_model của SketchUp connector sau khi đã mở file .skp
# (session_files.open_as_model). Lưu kết quả trả về thành faces.json.
# Đơn vị xuất ra: mm.
SKIP_LAYERS = {'E-LITE-EQPM', 'M-EQPM'}   # layer không cần cho bản vẽ kiến trúc
SKIP_COMPONENTS = {'Sumele'}              # nhân vật tỷ lệ
layers = []; out = []
def li(n):
    if n not in layers: layers.append(n)
    return layers.index(n)
def mul(a, b):
    return [sum(a[k*4+r]*b[c*4+k] for k in range(4)) for c in range(4) for r in range(4)]
def walk(es, M, layer, depth):
    for f in es.get_faces():
        l = f.get_layer().get_name(); l = l if l != 'Layer0' else layer
        if l in SKIP_LAYERS: continue
        loops = []
        for lp in [f.get_outer_loop()] + list(f.get_inner_loops()):
            a = []
            for v in lp.get_vertices():
                p = v.get_position(); x, y, z = p.x, p.y, p.z
                a.append(",".join([str(round((M[r]*x+M[4+r]*y+M[8+r]*z+M[12+r])/M[15]*25.4)) for r in range(3)]))
            loops.append(" ".join(a))
        out.append(str(li(l)) + ":" + "|".join(loops))
    if depth > 12: return
    for coll, isg in ((es.get_groups(), True), (es.get_instances(), False)):
        for g in coll:
            d = g.get_definition() if isg else g.get_component_definition()
            if d.get_name() in SKIP_COMPONENTS: continue
            l = g.get_layer().get_name(); l = l if l != 'Layer0' else layer
            if l in SKIP_LAYERS: continue
            walk(g.get_entities() if isg else d.get_entities(), mul(M, list(g.get_transform().values)), l, depth + 1)
walk(model.get_entities(), [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1], 'Layer0', 0)
result = {'layers': layers, 'n': len(out), 'faces': ";".join(out)}
