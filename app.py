import streamlit as st
import numpy as np
import cv2
from PIL import Image
from skimage.morphology import skeletonize, remove_small_objects
from skimage.filters import threshold_otsu
from skimage.metrics import structural_similarity as ssim
import networkx as nx
from scipy.spatial.distance import pdist, squareform
import json
import io
import math
import matplotlib.pyplot as plt
from io import BytesIO
import tempfile
import time
from gtts import gTTS
import os

# -------------------------------------------------------------
# Streamlit Settings
# -------------------------------------------------------------
st.set_page_config(page_title="Complete Kolam Platform", layout="wide")
st.title("🎯 Complete Kolam Analyzer + Sikku Generator Platform")

# -------------------------------------------------------------
# Sidebar Controls (Analyzer)
# -------------------------------------------------------------
st.sidebar.header("⚙️ Analyzer Controls")
blur_val = st.sidebar.slider("Gaussian Blur", 1, 11, 5, step=2)
min_area = st.sidebar.slider("Min Dot Area", 5, 200, 20)
recon_scale = st.sidebar.slider("Reconstruction Scale", 1, 6, 3)

# -------------------------------------------------------------
# Preprocess
# -------------------------------------------------------------
def preprocess(img_bgr, blur=5):
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (blur, blur), 0)
    t = threshold_otsu(gray)
    binary = (gray < t).astype(np.uint8)
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, np.ones((3,3),np.uint8), 1)
    binary = remove_small_objects(binary.astype(bool), min_size=64)
    return gray, (binary.astype(np.uint8) * 255)

# -------------------------------------------------------------
# Dot Detection
# -------------------------------------------------------------
def detect_dots(binary, min_area=20, max_area=3000):
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    dots = []
    for c in contours:
        a = cv2.contourArea(c)
        if min_area <= a <= max_area:
            M = cv2.moments(c)
            if M["m00"] != 0:
                dots.append((M["m10"]/M["m00"], M["m01"]/M["m00"]))
    return np.array(dots)

# -------------------------------------------------------------
# Skeleton & Graph
# -------------------------------------------------------------
def get_skeleton(binary):
    return (skeletonize(binary // 255).astype(np.uint8) * 255)

def skeleton_to_graph(skel):
    G = nx.Graph()
    h, w = skel.shape
    for y in range(h):
        for x in range(w):
            if skel[y, x] > 0:
                G.add_node((x, y))
                for dx, dy in [(-1,0),(1,0),(0,-1),(0,1),
                               (-1,-1),(1,-1),(-1,1),(1,1)]:
                    nx_, ny_ = x + dx, y + dy
                    if 0 <= nx_ < w and 0 <= ny_ < h and skel[ny_, nx_] > 0:
                        G.add_edge((x, y), (nx_, ny_))
    return G

def prune_graph(G):
    G.remove_nodes_from([n for n in G if G.degree(n) == 1])
    return G

# -------------------------------------------------------------
# TXT Export
# -------------------------------------------------------------
def export_kolam_blueprint(dots, G):
    data = {
        "dots": dots.tolist(),
        "nodes": [list(n) for n in G.nodes()],
        "edges": [list(map(list, e)) for e in G.edges()]
    }
    return json.dumps(data, indent=2)

# -------------------------------------------------------------
# TXT → Image Rebuild
# -------------------------------------------------------------
def recreate_kolam_from_blueprint(data, size=900, scale=3):
    canvas = np.ones((size, size, 3), dtype=np.uint8) * 255
    edges = [(tuple(e[0]), tuple(e[1])) for e in data["edges"]]
    if not edges:
        return canvas

    xs = [p[0] for e in edges for p in e]
    ys = [p[1] for e in edges for p in e]
    minx, maxx = min(xs), max(xs)
    miny, maxy = min(ys), max(ys)

    width = maxx - minx
    height = maxy - miny
    scale = min(scale, size/(width+10), size/(height+10))
    offx = (size - width*scale) // 2
    offy = (size - height*scale) // 2

    for (x1, y1), (x2, y2) in edges:
        p1 = (int((x1-minx)*scale+offx), int((y1-miny)*scale+offy))
        p2 = (int((x2-minx)*scale+offx), int((y2-miny)*scale+offy))
        cv2.line(canvas, p1, p2, (0, 0, 0), 2)

    return canvas

# -------------------------------------------------------------
# Accuracy
# -------------------------------------------------------------
def true_accuracy(ref_skel, test_skel):
    h = min(ref_skel.shape[0], test_skel.shape[0])
    w = min(ref_skel.shape[1], test_skel.shape[1])
    score, _ = ssim(ref_skel[:h,:w], test_skel[:h,:w], full=True)
    return score * 100

# =============================================================
# ✅ SIKKU KOLAM GENERATOR (BEZIER)
# =============================================================
def bezier_curve(p1, p2, control, steps=30):
    t = np.linspace(0,1,steps)
    x = (1-t)**2 * p1[0] + 2*(1-t)*t*control[0] + t**2*p2[0]
    y = (1-t)**2 * p1[1] + 2*(1-t)*t*control[1] + t**2*p2[1]
    return np.stack([x,y], axis=1)

def generate_dots_grid(rows, cols, spacing):
    start_x = -(cols * spacing) / 2 + spacing / 2
    start_y = (rows * spacing) / 2 - spacing / 2
    return [[(start_x + j*spacing, start_y - i*spacing) for j in range(cols)] for i in range(rows)]

def generate_frames(rows, cols, spacing, offset_ratio, dot_color, loop_color):
    offset = spacing * offset_ratio
    dots = generate_dots_grid(rows, cols, spacing)
    frames = []

    fig, ax = plt.subplots(figsize=(cols/2, rows/2))
    ax.set_aspect('equal')
    ax.axis('off')

    for row in dots:
        for x, y in row:
            ax.plot(x, y, 'o', color=dot_color, markersize=6)

    for i in range(rows-1):
        for j in range(cols-1):
            p1, p2, p3, p4 = dots[i][j], dots[i][j+1], dots[i+1][j+1], dots[i+1][j]
            m12 = ((p1[0]+p2[0])/2, p1[1])
            m23 = (p2[0], (p2[1]+p3[1])/2)
            m34 = ((p3[0]+p4[0])/2, p3[1])
            m41 = (p4[0], (p4[1]+p1[1])/2)
            curves = [
                (m12,m23,(p2[0]+offset,p2[1]+offset)),
                (m23,m34,(p3[0]+offset,p3[1]-offset)),
                (m34,m41,(p4[0]-offset,p4[1]-offset)),
                (m41,m12,(p1[0]-offset,p1[1]+offset))
            ]
            for p_start, p_end, control in curves:
                pts = bezier_curve(p_start, p_end, control)
                ax.plot(pts[:,0], pts[:,1], color=loop_color, linewidth=1.5)
                fig.canvas.draw()
                buf = BytesIO()
                fig.savefig(buf, format='png', bbox_inches='tight')
                buf.seek(0)
                frames.append(buf.getvalue())

    plt.close(fig)
    return frames

def speak(text):
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
    tts = gTTS(text=text, lang='en')
    tts.save(tmp.name)
    return tmp.name

# =============================================================
# ✅ TABS UI
# =============================================================
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "✅ Step 1: Upload Kolam",
    "✅ Step 2: Download TXT",
    "✅ Step 3: Rebuild",
    "✅ Step 4: Compare",
    "🌀 Step 5: Sikku Kolam Generator"
])

# -------------------------------------------------------------
# STEP 1 — Upload Kolam
# -------------------------------------------------------------
with tab1:
    uploaded = st.file_uploader("Upload Kolam Image", ["jpg","jpeg","png"])
    if uploaded:
        img = Image.open(uploaded).convert("RGB")
        arr = np.array(img)
        bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)

        gray,binary = preprocess(bgr, blur_val)
        skel = get_skeleton(binary)
        dots = detect_dots(binary, min_area)
        G = prune_graph(skeleton_to_graph(skel))

        st.session_state["original"] = arr
        st.session_state["dots"] = dots
        st.session_state["graph"] = G

        c1,c2,c3 = st.columns(3)
        c1.image(arr)
        c2.image(binary)
        c3.image(skel)

# -------------------------------------------------------------
# STEP 2 — Download TXT
# -------------------------------------------------------------
with tab2:
    if "dots" in st.session_state and "graph" in st.session_state:
        blueprint_txt = export_kolam_blueprint(
            st.session_state["dots"],
            st.session_state["graph"]
        )
        st.download_button("📥 Download Blueprint TXT", blueprint_txt, "kolam_blueprint.txt")

# -------------------------------------------------------------
# STEP 3 — Rebuild from TXT
# -------------------------------------------------------------
with tab3:
    blueprint_file = st.file_uploader("Upload TXT", ["txt"])
    if blueprint_file:
        data = json.loads(blueprint_file.read().decode("utf-8"))
        rebuilt = recreate_kolam_from_blueprint(data, scale=recon_scale)
        st.session_state["rebuilt"] = rebuilt
        st.image(rebuilt)

# -------------------------------------------------------------
# STEP 4 — Compare
# -------------------------------------------------------------
with tab4:
    if "original" in st.session_state and "rebuilt" in st.session_state:
        orig = st.session_state["original"]
        rebuilt = st.session_state["rebuilt"]

        c1,c2 = st.columns(2)
        c1.image(orig, caption="Original")
        c2.image(rebuilt, caption="Rebuilt")

        _,bin1 = preprocess(cv2.cvtColor(orig, cv2.COLOR_RGB2BGR), blur_val)
        _,bin2 = preprocess(cv2.cvtColor(rebuilt, cv2.COLOR_RGB2BGR), blur_val)

        acc = true_accuracy(get_skeleton(bin1), get_skeleton(bin2))
        st.metric("✅ Match Accuracy", f"{acc:.2f}%")

# -------------------------------------------------------------
# ✅ STEP 5 — SIKKU KOLAM GENERATOR
# -------------------------------------------------------------
with tab5:
    st.subheader("✨ Professional Sikku Kolam Generator")

    rows = st.slider("Rows", 3, 30, 10)
    cols = st.slider("Columns", 3, 30, 10)
    spacing = st.slider("Dot Spacing", 20, 80, 50)
    offset_ratio = st.slider("Curve Offset Ratio", 0.1, 1.0, 0.4)
    animation_speed = st.slider("Animation speed (s)", 0.01, 0.2, 0.05)
    dot_color = st.color_picker("Dot Color", "#FF0000")
    loop_color = st.color_picker("Loop Color", "#000000")
    enable_tts = st.checkbox("Enable Voice", value=True)

    if st.button("Generate Sikku Kolam"):
        frames = generate_frames(rows, cols, spacing, offset_ratio, dot_color, loop_color)

        if enable_tts:
            audio_file = speak(f"Drawing Sikku Kolam with {rows} rows and {cols} columns")
            st.audio(audio_file)
            os.remove(audio_file)

        anim_slot = st.empty()
        for f in frames:
            anim_slot.image(Image.open(BytesIO(f)))
            time.sleep(animation_speed)

        last_frame = Image.open(BytesIO(frames[-1]))
        buf_png = BytesIO()
        last_frame.save(buf_png, format='PNG')
        buf_png.seek(0)
        st.download_button("📥 Download PNG", buf_png, "sikku_kolam.png")
