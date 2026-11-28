
import socket
import math
import time
import random
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import queue
import csv

# =====================================================
# SENTRIX 2.0 - TCP PORT SCANNER  (V3: LIVE VALUES + LIGHTING)
# =====================================================

BG = "#050A12"
PANEL = "#0B1726"
PANEL2 = "#102236"
BLUE = "#008DCE"
CYAN = "#00E5FF"
WHITE = "#EAF7FF"
GREEN = "#00F5A0"
RED = "#FF4D70"
MUTED = "#7597B2"
ORANGE = "#FFBD59"
BORDER = "#164564"

SERVICES = {
    20: "FTP Data",
    21: "FTP",
    22: "SSH",
    23: "Telnet",
    25: "SMTP",
    53: "DNS",
    80: "HTTP",
    110: "POP3",
    143: "IMAP",
    443: "HTTPS",
    3306: "MySQL",
    5432: "PostgreSQL",
    8000: "Development Server",
    8080: "HTTP Proxy"
}

LOGO_TEXT = "◈ SENTRIX"

events = queue.Queue()
scanning = False
scan_results = []
current_filter = "ALL"
led_position = 0
phase = 0.0
radar_angle = 0
status_mode = "ready"
rows_frame = 0

# Animated counters
targets = {"open": 0, "closed": 0, "total": 0}
shown = {"open": 0, "closed": 0, "total": 0}
counter_labels = {}

# Table animation state
row_status = {}      # iid -> status
flashing = set()     # naye rows jo abhi flash ho rahi hain
revealing = set()    # rows jinki value decode ho rahi hai
wave_iid = None      # row jis par light wave abhi hai

# Lightning state
bolts = []
bolt_life = 0
last_bolt = 0.0

# Mouse spotlight
mouse_pos = None


# =====================================================
# HELPERS
# =====================================================

def blend(c1, c2, t):
    """Do hex colors ko mix karta hai (t=0 -> c1, t=1 -> c2)."""
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    r = int(r1 + (r2 - r1) * t)
    g = int(g1 + (g2 - g1) * t)
    b = int(b1 + (b2 - b1) * t)
    return "#%02x%02x%02x" % (r, g, b)


def status_text(status, frame):
    """Status ke saath chalta hua glyph."""

    if status == "OPEN":
        return ["◉", "●", "◎", "●"][frame % 4] + " OPEN"

    if status == "CLOSED":
        return ["✕", "✖"][(frame // 2) % 2] + " CLOSED"

    return ["⚠", "△"][frame % 2] + " ERROR"


# =====================================================
# PORT SCANNER
# =====================================================

def scan_port(target, port):

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:

            s.settimeout(1)
            result = s.connect_ex((target, port))

        status = "OPEN" if result == 0 else "CLOSED"
        service = SERVICES.get(port, "Unknown")

        return port, status, service

    except socket.error:
        return port, "ERROR", SERVICES.get(port, "Unknown")


# =====================================================
# MAIN WINDOW
# =====================================================

root = tk.Tk()

root.title("SENTRIX 2.0 | CYBER SECURITY SYSTEM")

screen_w = root.winfo_screenwidth()
screen_h = root.winfo_screenheight()

win_w = min(1200, screen_w - 40)
win_h = min(800, screen_h - 110)
pos_x = (screen_w - win_w) // 2
pos_y = 10

root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
root.minsize(600, 400)
root.resizable(True, True)
root.configure(bg=BG)

try:
    root.attributes("-alpha", 0.0)
except tk.TclError:
    pass

# =====================================================
# WINDOW STYLE
# =====================================================

style = ttk.Style()
style.theme_use("clam")

style.configure(
    "Treeview",
    background=PANEL,
    foreground=WHITE,
    fieldbackground=PANEL,
    rowheight=32,
    font=("Consolas", 11),
    borderwidth=0
)

style.configure(
    "Treeview.Heading",
    background=PANEL2,
    foreground=CYAN,
    font=("Consolas", 10, "bold"),
    relief="flat"
)

style.map(
    "Treeview",
    background=[("selected", "#155079")],
    foreground=[("selected", WHITE)]
)

style.configure(
    "Neon.Horizontal.TProgressbar",
    troughcolor="#172C40",
    background=CYAN,
    bordercolor=BG,
    lightcolor=CYAN,
    darkcolor=BLUE
)

style.configure(
    "Vertical.TScrollbar",
    background=PANEL2,
    troughcolor=BG,
    arrowcolor=CYAN
)

# =====================================================
# SCROLLABLE PAGE
# =====================================================

outer = tk.Frame(root, bg=BG)
outer.pack(fill="both", expand=True)

page_canvas = tk.Canvas(
    outer,
    bg=BG,
    highlightthickness=0
)

page_scroll = ttk.Scrollbar(
    outer,
    orient="vertical",
    command=page_canvas.yview
)

page_canvas.configure(yscrollcommand=page_scroll.set)

page_scroll.pack(side="right", fill="y")
page_canvas.pack(side="left", fill="both", expand=True)

container = tk.Frame(page_canvas, bg=BG)

container_window = page_canvas.create_window(
    (0, 0),
    window=container,
    anchor="nw"
)


def on_container_configure(event):
    page_canvas.configure(scrollregion=page_canvas.bbox("all"))


def on_canvas_configure(event):
    page_canvas.itemconfig(container_window, width=event.width)


container.bind("<Configure>", on_container_configure)
page_canvas.bind("<Configure>", on_canvas_configure)


def on_mousewheel(event):

    if isinstance(event.widget, ttk.Treeview):
        return

    if container.winfo_reqheight() <= page_canvas.winfo_height():
        return

    if event.num == 4:
        page_canvas.yview_scroll(-3, "units")
    elif event.num == 5:
        page_canvas.yview_scroll(3, "units")
    else:
        page_canvas.yview_scroll(int(-event.delta / 120) * 3, "units")


root.bind_all("<MouseWheel>", on_mousewheel)
root.bind_all("<Button-4>", on_mousewheel)
root.bind_all("<Button-5>", on_mousewheel)

# =====================================================
# HEADER  (logo + typing subtitle + RADAR)
# =====================================================

header = tk.Frame(container, bg=BG)
header.pack(fill="x", padx=28, pady=(18, 6))

logo = tk.Label(
    header,
    text=LOGO_TEXT,
    bg=BG,
    fg=CYAN,
    font=("Consolas", 28, "bold")
)

logo.pack(side="left")

RADAR_SIZE = 76

radar = tk.Canvas(
    header,
    width=RADAR_SIZE,
    height=RADAR_SIZE,
    bg=BG,
    highlightthickness=0
)

radar.pack(side="right", padx=(12, 0))

SUBTITLE_TEXT = "CYBER SECURITY  //  TCP ANALYSIS"

subtitle = tk.Label(
    header,
    text="",
    bg=BG,
    fg=MUTED,
    font=("Consolas", 10),
    width=len(SUBTITLE_TEXT) + 2,
    anchor="w"
)

subtitle.pack(side="right", pady=12)

divider = tk.Frame(
    container,
    bg=CYAN,
    height=2
)

divider.pack(fill="x", padx=28)

# =====================================================
# PARTICLE NETWORK BANNER  (+ mouse spotlight + lightning)
# =====================================================

particle_canvas = tk.Canvas(
    container,
    height=56,
    bg=BG,
    highlightthickness=0
)

particle_canvas.pack(fill="x", padx=28, pady=(6, 0))

particles = [
    [
        random.uniform(0, 1400),
        random.uniform(5, 50),
        random.uniform(-0.7, 0.7),
        random.uniform(-0.3, 0.3)
    ]
    for _ in range(32)
]


def on_banner_motion(event):
    global mouse_pos
    mouse_pos = (event.x, event.y)


def on_banner_leave(event):
    global mouse_pos
    mouse_pos = None


particle_canvas.bind("<Motion>", on_banner_motion)
particle_canvas.bind("<Leave>", on_banner_leave)


def trigger_lightning(force=False):
    """Banner mein bijli giraati hai."""

    global bolts, bolt_life, last_bolt

    now = time.monotonic()

    if not force and now - last_bolt < 0.9:
        return

    w = particle_canvas.winfo_width()
    h = max(particle_canvas.winfo_height(), 56)

    if w <= 1:
        return

    last_bolt = now

    x = random.uniform(w * 0.1, w * 0.9)
    segs = 7
    pts = [(x, 0)]

    for i in range(1, segs + 1):
        x += random.uniform(-28, 28)
        pts.append((x, h * i / segs))

    # Ek chhoti branch
    mid = pts[3]
    bx, by = mid
    branch = [mid]

    direction = random.choice((-1, 1))

    for i in range(3):
        bx += direction * random.uniform(6, 30)
        by += h / 7
        branch.append((bx, by))

    bolts = [pts, branch]
    bolt_life = 9


def random_lightning():

    if random.random() < 0.8:
        trigger_lightning(True)

    root.after(random.randint(4000, 9000), random_lightning)


def animate_particles():

    global bolt_life

    particle_canvas.delete("all")

    w = particle_canvas.winfo_width()
    h = particle_canvas.winfo_height()

    if w > 1:

        # ---- Lightning flash ----
        if bolt_life > 0:

            inten = bolt_life / 9

            # Flicker
            if bolt_life in (5, 4):
                inten *= 0.35

            particle_canvas.config(bg=blend(BG, "#123B5C", inten * 0.8))
            divider.config(bg=blend(CYAN, "#FFFFFF", inten))

        # ---- Mouse spotlight ----
        if mouse_pos:

            mx, my = mouse_pos

            for rad, col in ((75, "#08202F"), (48, "#0A3045"), (24, "#0D4560")):

                particle_canvas.create_oval(
                    mx - rad, my - rad, mx + rad, my + rad,
                    fill=col,
                    outline=""
                )

        speed = 3.2 if scanning else 1.0

        for p in particles:

            p[0] = (p[0] + p[2] * speed) % w
            p[1] += p[3] * speed

            if p[1] < 4 or p[1] > h - 4:
                p[3] *= -1
                p[1] = max(4, min(h - 4, p[1]))

        for i in range(len(particles)):

            for j in range(i + 1, len(particles)):

                a = particles[i]
                b = particles[j]

                d = math.hypot(a[0] - b[0], a[1] - b[1])

                if d < 120:

                    particle_canvas.create_line(
                        a[0], a[1], b[0], b[1],
                        fill=blend("#0E7FA8", BG, d / 120)
                    )

        for p in particles:

            near = False

            if mouse_pos:
                near = math.hypot(p[0] - mouse_pos[0], p[1] - mouse_pos[1]) < 80

            size = 3.5 if near else 2

            particle_canvas.create_oval(
                p[0] - size, p[1] - size, p[0] + size, p[1] + size,
                fill=WHITE if near else CYAN,
                outline=""
            )

        # ---- Lightning bolts ----
        if bolt_life > 0:

            inten = bolt_life / 9

            if bolt_life in (5, 4):
                inten *= 0.35

            for pts in bolts:

                flat = [c for pt in pts for c in pt]

                particle_canvas.create_line(
                    *flat,
                    fill=blend(BG, "#0E5A80", inten),
                    width=8
                )

                particle_canvas.create_line(
                    *flat,
                    fill=blend(BG, CYAN, inten),
                    width=4
                )

                particle_canvas.create_line(
                    *flat,
                    fill=blend(BG, "#FFFFFF", inten),
                    width=1.5
                )

            bolt_life -= 1

            if bolt_life == 0:
                particle_canvas.config(bg=BG)
                divider.config(bg=CYAN)

    root.after(45, animate_particles)


# =====================================================
# ANIMATED LED BAR
# =====================================================

led_canvas = tk.Canvas(
    container,
    height=8,
    bg=BG,
    highlightthickness=0
)

led_canvas.pack(fill="x", padx=28, pady=8)


def animate_led():

    global led_position

    led_canvas.delete("all")

    width = led_canvas.winfo_width()

    if width > 1:

        led_canvas.create_rectangle(
            0, 2, width, 5,
            fill="#102A40",
            outline=""
        )

        x = led_position % (width + 200)

        for i in range(14):

            x0 = x - (i + 1) * 14

            led_canvas.create_rectangle(
                x0, 1, x0 + 14, 6,
                fill=blend(CYAN, "#102A40", i / 14),
                outline=""
            )

        led_position += 18 if scanning else 8

    root.after(30, animate_led)


# =====================================================
# TARGET CONFIGURATION
# =====================================================

config = tk.Frame(
    container,
    bg=PANEL,
    padx=20,
    pady=18,
    highlightthickness=2,
    highlightbackground=BORDER
)

config.pack(fill="x", padx=28, pady=10)

config_title = tk.Label(
    config,
    text="TARGET CONFIGURATION",
    bg=PANEL,
    fg=CYAN,
    font=("Consolas", 13, "bold")
)

config_title.grid(
    row=0,
    column=0,
    columnspan=3,
    sticky="w",
    pady=(0, 15)
)

for col in range(3):
    config.grid_columnconfigure(col, weight=1)


def create_input(parent, title, value, column):

    tk.Label(
        parent,
        text=title,
        bg=PANEL,
        fg=MUTED,
        font=("Consolas", 10)
    ).grid(
        row=1,
        column=column,
        sticky="w",
        padx=8
    )

    entry = tk.Entry(
        parent,
        bg="#14263A",
        fg=WHITE,
        insertbackground=CYAN,
        font=("Consolas", 12),
        relief="flat",
        width=15,
        highlightthickness=2,
        highlightbackground="#14263A",
        highlightcolor=CYAN
    )

    entry.insert(0, value)

    entry.grid(
        row=2,
        column=column,
        padx=8,
        pady=10,
        sticky="ew",
        ipady=9
    )

    return entry


ip_entry = create_input(
    config, "IP ADDRESS", "127.0.0.1", 0
)

start_entry = create_input(
    config, "START PORT", "1", 1
)

end_entry = create_input(
    config, "END PORT", "100", 2
)

# =====================================================
# STATISTICS
# =====================================================

stats = tk.Frame(container, bg=BG)
stats.pack(fill="x", padx=28, pady=12)

stat_cards = []


def create_stat(parent, title, color, key):

    card = tk.Frame(
        parent,
        bg=PANEL,
        highlightbackground=BORDER,
        highlightthickness=2,
        padx=10,
        pady=12
    )

    card.pack(
        side="left",
        expand=True,
        fill="x",
        padx=6
    )

    tk.Label(
        card,
        text=title,
        bg=PANEL,
        fg=MUTED,
        font=("Consolas", 10)
    ).pack()

    value = tk.Label(
        card,
        text="0",
        bg=PANEL,
        fg=color,
        font=("Consolas", 25, "bold")
    )

    value.pack(pady=4)

    stat_cards.append((card, color, value))
    counter_labels[key] = value

    return value


open_value = create_stat(
    stats, "OPEN PORTS", GREEN, "open"
)

closed_value = create_stat(
    stats, "CLOSED PORTS", RED, "closed"
)

total_value = create_stat(
    stats, "TOTAL SCANNED", CYAN, "total"
)


def tick_counters():

    for key in targets:

        if shown[key] < targets[key]:

            diff = targets[key] - shown[key]
            shown[key] += max(1, diff // 4)

        elif shown[key] > targets[key]:

            shown[key] = targets[key]

        counter_labels[key].config(text=str(shown[key]))

    root.after(30, tick_counters)


def reset_counters():

    for key in targets:
        targets[key] = 0
        shown[key] = 0
        counter_labels[key].config(text="0")


# =====================================================
# STATUS AND BUTTONS
# =====================================================

controls = tk.Frame(container, bg=BG)

controls.pack(
    fill="x",
    padx=30,
    pady=12
)


def make_button(parent, text, color, command, hover="#0A8CC4"):

    btn = tk.Button(
        parent,
        text=text,
        bg=color,
        fg=WHITE,
        activebackground=CYAN,
        activeforeground=BG,
        font=("Consolas", 10, "bold"),
        relief="flat",
        padx=16,
        pady=11,
        cursor="hand2",
        command=command,
        highlightthickness=2,
        highlightbackground=BG
    )

    btn.base = color

    def on_enter(event):
        if str(btn["state"]) != "disabled":
            btn.config(bg=hover, highlightbackground=CYAN)

    def on_leave(event):
        if str(btn["state"]) != "disabled":
            btn.config(bg=btn.base, highlightbackground=BG)

    btn.bind("<Enter>", on_enter)
    btn.bind("<Leave>", on_leave)

    return btn


status_label = tk.Label(
    controls,
    text="● SYSTEM READY",
    bg=BG,
    fg=GREEN,
    font=("Consolas", 10, "bold")
)

STATUS_INFO = {
    "ready": ("● SYSTEM READY", GREEN),
    "scanning": ("● SYSTEM SCANNING", CYAN),
    "done": ("● SCANNING COMPLETED", GREEN),
    "error": ("● SCAN ERROR", RED),
}


def set_status(mode):

    global status_mode

    status_mode = mode

    text, color = STATUS_INFO[mode]

    status_label.config(text=text, fg=color)


# =====================================================
# RESULTS FILTER
# =====================================================

def update_table():

    for item in result_table.get_children():
        result_table.delete(item)

    row_status.clear()
    flashing.clear()
    revealing.clear()

    for port, status, service in scan_results:

        if current_filter != "ALL" and status != current_filter:
            continue

        iid = result_table.insert(
            "",
            "end",
            values=(port, status_text(status, rows_frame), service),
            tags=(status.lower(),)
        )

        row_status[iid] = status


def set_filter(value):

    global current_filter

    current_filter = value

    update_table()

    for name, button in filter_buttons.items():

        if name == value:

            button.config(
                bg="#075E83",
                fg=CYAN,
                highlightbackground=CYAN
            )

        else:

            button.config(
                bg=PANEL2,
                fg=WHITE,
                highlightbackground=PANEL
            )


# =====================================================
# SCAN START
# =====================================================

def start_scan():

    global scanning, scan_results

    if scanning:
        return

    target = ip_entry.get().strip()

    try:

        socket.inet_aton(target)

        if target != "127.0.0.1":

            messagebox.showwarning(
                "Security Restriction",
                "Only localhost 127.0.0.1 is allowed."
            )

            return

        start = int(start_entry.get())
        end = int(end_entry.get())

        if not (1 <= start <= end <= 65535):
            raise ValueError

    except (ValueError, OSError):

        messagebox.showerror(
            "Invalid Input",
            "Enter a valid localhost IP and port range."
        )

        return

    scanning = True
    scan_results = []

    set_filter("ALL")
    reset_counters()

    progress["value"] = 0
    progress["maximum"] = end - start + 1

    scan_button.config(
        state="disabled",
        text="◉ SCANNING...",
        bg="#0B4A68"
    )

    set_status("scanning")

    trigger_lightning(True)

    threading.Thread(
        target=run_scan,
        args=(target, start, end),
        daemon=True
    ).start()


# =====================================================
# MULTITHREADED SCANNER
# =====================================================

def run_scan(target, start, end):

    try:

        with ThreadPoolExecutor(max_workers=20) as executor:

            tasks = [
                executor.submit(scan_port, target, port)
                for port in range(start, end + 1)
            ]

            for task in as_completed(tasks):

                events.put(
                    ("result", task.result())
                )

        events.put(("done", None))

    except Exception as error:

        events.put(("error", str(error)))


# =====================================================
# CLEAR RESULTS
# =====================================================

def clear_results():

    if scanning:
        return

    scan_results.clear()

    update_table()
    reset_counters()

    progress["value"] = 0

    set_status("ready")


# =====================================================
# EXPORT CSV
# =====================================================

def export_results():

    if not scan_results:

        messagebox.showinfo(
            "No Results",
            "Please scan ports before exporting."
        )

        return

    path = filedialog.asksaveasfilename(
        defaultextension=".csv",
        filetypes=[("CSV Files", "*.csv")],
        initialfile="SENTRIX_scan_results.csv"
    )

    if not path:
        return

    with open(path, "w", newline="", encoding="utf-8") as file:

        writer = csv.writer(file)

        writer.writerow([
            "Port",
            "Status",
            "Service"
        ])

        writer.writerows(scan_results)

    messagebox.showinfo(
        "Export Complete",
        "Results exported successfully!"
    )


# =====================================================
# CONTROL BUTTONS
# =====================================================

scan_button = make_button(
    controls,
    "▶ START SCANNING",
    "#006D9E",
    start_scan,
    hover="#0A9BDB"
)

scan_button.pack(side="left", padx=5)

clear_button = make_button(
    controls,
    "CLEAR RESULTS",
    PANEL2,
    clear_results,
    hover="#1A3A57"
)

clear_button.pack(side="left", padx=5)

export_button = make_button(
    controls,
    "↓ EXPORT CSV",
    PANEL2,
    export_results,
    hover="#1A3A57"
)

export_button.pack(side="left", padx=5)

status_label.pack(side="right", padx=8)

# =====================================================
# PROGRESS BAR
# =====================================================

progress = ttk.Progressbar(
    container,
    style="Neon.Horizontal.TProgressbar",
    mode="determinate"
)

progress.pack(
    fill="x",
    padx=34,
    pady=8
)

# =====================================================
# RESULTS PANEL
# =====================================================

results_panel = tk.Frame(
    container,
    bg=PANEL,
    padx=14,
    pady=12,
    highlightthickness=2,
    highlightbackground=BORDER
)

results_panel.pack(
    fill="both",
    expand=True,
    padx=28,
    pady=10
)

title_row = tk.Frame(
    results_panel,
    bg=PANEL
)

title_row.pack(fill="x", pady=(0, 12))

results_title = tk.Label(
    title_row,
    text="LIVE SCAN RESULTS",
    bg=PANEL,
    fg=CYAN,
    font=("Consolas", 14, "bold")
)

results_title.pack(side="left")

live_label = tk.Label(
    title_row,
    text="● LIVE DATA",
    bg=PANEL,
    fg=GREEN,
    font=("Consolas", 9, "bold")
)

live_label.pack(side="right")

# =====================================================
# FILTER BUTTONS
# =====================================================

filter_panel = tk.Frame(
    results_panel,
    bg=PANEL
)

filter_panel.pack(
    fill="x",
    pady=(0, 12)
)

filter_buttons = {}

for value, label in [
    ("ALL", "ALL PORTS"),
    ("OPEN", "OPEN PORTS"),
    ("CLOSED", "CLOSED PORTS")
]:

    button = tk.Button(
        filter_panel,
        text=label,
        bg=PANEL2,
        fg=WHITE,
        relief="flat",
        font=("Consolas", 9, "bold"),
        padx=14,
        pady=8,
        cursor="hand2",
        highlightthickness=1,
        highlightbackground=PANEL,
        command=lambda v=value: set_filter(v)
    )

    def on_enter(event, v=value, b=button):
        if current_filter != v:
            b.config(bg="#173A57", highlightbackground=BLUE)

    def on_leave(event, v=value, b=button):
        if current_filter == v:
            b.config(bg="#075E83", highlightbackground=CYAN)
        else:
            b.config(bg=PANEL2, highlightbackground=PANEL)

    button.bind("<Enter>", on_enter)
    button.bind("<Leave>", on_leave)

    button.pack(side="left", padx=4)

    filter_buttons[value] = button

# =====================================================
# RESPONSIVE TABLE
# =====================================================

table_frame = tk.Frame(
    results_panel,
    bg=PANEL
)

table_frame.pack(
    fill="both",
    expand=True
)

table_frame.grid_rowconfigure(0, weight=1)
table_frame.grid_columnconfigure(0, weight=1)

columns = (
    "port",
    "status",
    "service"
)

result_table = ttk.Treeview(
    table_frame,
    columns=columns,
    show="headings",
    height=10
)

result_table.heading("port", text="PORT NUMBER")
result_table.heading("status", text="PORT STATUS")
result_table.heading("service", text="SERVICE NAME")

result_table.column(
    "port",
    width=150,
    minwidth=80,
    stretch=True,
    anchor="center"
)

result_table.column(
    "status",
    width=180,
    minwidth=100,
    stretch=True,
    anchor="center"
)

result_table.column(
    "service",
    width=250,
    minwidth=100,
    stretch=True,
    anchor="center"
)

# Ye 3 tags animate_pulse() mein har frame breathe karte hain
result_table.tag_configure("open", foreground=GREEN, background="#102B29")
result_table.tag_configure("closed", foreground=RED, background=PANEL)
result_table.tag_configure("error", foreground=ORANGE, background=PANEL)

# Nayi row ka flash
result_table.tag_configure("flash_open", foreground=WHITE, background="#1E7A60")
result_table.tag_configure("flash_closed", foreground=WHITE, background="#5A2236")
result_table.tag_configure("flash_error", foreground=BG, background=ORANGE)

# Rows par se guzarti light wave
result_table.tag_configure("wave_open", foreground="#FFFFFF", background="#1F9C77")
result_table.tag_configure("wave_closed", foreground="#FFFFFF", background="#7A2A44")
result_table.tag_configure("wave_error", foreground=BG, background="#C99340")

vertical_scroll = ttk.Scrollbar(
    table_frame,
    orient="vertical",
    command=result_table.yview
)

horizontal_scroll = ttk.Scrollbar(
    table_frame,
    orient="horizontal",
    command=result_table.xview
)

result_table.configure(
    yscrollcommand=vertical_scroll.set,
    xscrollcommand=horizontal_scroll.set
)

result_table.grid(row=0, column=0, sticky="nsew")
vertical_scroll.grid(row=0, column=1, sticky="ns")
horizontal_scroll.grid(row=1, column=0, sticky="ew")

set_filter("ALL")

# =====================================================
# TABLE VALUE ANIMATIONS
# =====================================================

def reveal(iid, port, status, service, step=0):
    """Nayi row: port number decode hota hai, service name type hota hai."""

    total_steps = 8

    try:

        if step < total_steps:

            digits = str(port)

            if step < 6:
                shown_port = "".join(
                    random.choice("0123456789ABCDEF#") for _ in digits
                )
            else:
                shown_port = digits

            n = len(service) * step // (total_steps - 1)

            typed = service[:n] + ("▌" if n < len(service) else "")

            result_table.item(
                iid,
                values=(shown_port, status_text(status, step), typed)
            )

            root.after(
                45,
                lambda: reveal(iid, port, status, service, step + 1)
            )

        else:

            result_table.item(
                iid,
                values=(port, status_text(status, rows_frame), service)
            )

            revealing.discard(iid)

    except tk.TclError:
        revealing.discard(iid)


def visible_rows():
    """Table mein jo rows abhi screen par dikh rahi hain."""

    rows = []

    height = result_table.winfo_height()

    for y in range(28, height, 14):

        iid = result_table.identify_row(y)

        if iid and iid not in rows:
            rows.append(iid)

    return rows


def animate_rows():
    """Visible rows mein glyph chalta hai aur light wave guzarti hai."""

    global rows_frame, wave_iid

    rows_frame += 1

    rows = visible_rows()

    # Chalta hua status glyph
    for iid in rows:

        status = row_status.get(iid)

        if status and iid not in revealing:

            try:
                result_table.set(iid, "status", status_text(status, rows_frame))
            except tk.TclError:
                pass

    # Pichli wave wali row ko normal karo
    if wave_iid and wave_iid in row_status and wave_iid not in flashing:

        try:
            result_table.item(
                wave_iid,
                tags=(row_status[wave_iid].lower(),)
            )
        except tk.TclError:
            pass

    wave_iid = None

    # Nayi wave: upar se neeche, thoda pause, phir dobara
    if rows:

        idx = rows_frame % (len(rows) + 3)

        if idx < len(rows):

            iid = rows[idx]

            if iid in row_status and iid not in flashing:

                try:
                    result_table.item(
                        iid,
                        tags=("wave_" + row_status[iid].lower(),)
                    )
                    wave_iid = iid
                except tk.TclError:
                    pass

    root.after(110, animate_rows)


# =====================================================
# RADAR ANIMATION
# =====================================================

blips = []


def radar_ping(status):

    if status == "OPEN":
        color = GREEN
    elif status == "CLOSED":
        if random.random() > 0.25:
            return
        color = RED
    else:
        color = ORANGE

    blips.append([
        random.uniform(0, 360),
        random.uniform(6, 30),
        1.0,
        color
    ])


def animate_radar():

    global radar_angle

    radar.delete("all")

    c = RADAR_SIZE / 2
    r = c - 4

    for k in (1.0, 0.66, 0.33):

        radar.create_oval(
            c - r * k, c - r * k, c + r * k, c + r * k,
            outline=BORDER
        )

    radar.create_line(c - r, c, c + r, c, fill=BORDER)
    radar.create_line(c, c - r, c, c + r, fill=BORDER)

    for i in range(14):

        ang = math.radians(radar_angle + i * 4)

        radar.create_line(
            c, c,
            c + r * math.cos(ang),
            c - r * math.sin(ang),
            fill=blend(CYAN, BG, i / 14),
            width=2
        )

    for b in blips[:]:

        ang = math.radians(b[0])

        x = c + b[1] * math.cos(ang)
        y = c - b[1] * math.sin(ang)

        size = 1.5 + 2.5 * b[2]

        radar.create_oval(
            x - size, y - size, x + size, y + size,
            fill=blend(BG, b[3], b[2]),
            outline=""
        )

        b[2] -= 0.03

        if b[2] <= 0:
            blips.remove(b)

    radar_angle = (radar_angle - (14 if scanning else 4)) % 360

    root.after(40, animate_radar)


# =====================================================
# LIVE EVENT PROCESSING
# =====================================================

def unflash(iid, status):

    flashing.discard(iid)

    try:
        result_table.item(iid, tags=(status.lower(),))
    except tk.TclError:
        pass


def process_events():

    global scanning

    try:

        while True:

            event, data = events.get_nowait()

            if event == "result":

                port, status, service = data

                scan_results.append(
                    (port, status, service)
                )

                total = len(scan_results)

                targets["total"] = total

                if status == "OPEN":
                    targets["open"] += 1

                elif status == "CLOSED":
                    targets["closed"] += 1

                progress["value"] = total

                radar_ping(status)

                # Open port mila to bijli
                if status == "OPEN":
                    trigger_lightning()

                if current_filter == "ALL" or current_filter == status:

                    iid = result_table.insert(
                        "",
                        "end",
                        values=(port, status_text(status, rows_frame), service),
                        tags=("flash_" + status.lower(),)
                    )

                    row_status[iid] = status
                    flashing.add(iid)

                    result_table.see(iid)

                    # Zyada bade scan mein decode effect skip (speed ke liye)
                    if total <= 400:
                        revealing.add(iid)
                        reveal(iid, port, status, service, 0)

                    root.after(
                        450,
                        lambda i=iid, s=status: unflash(i, s)
                    )

            elif event == "done":

                scanning = False

                scan_button.config(
                    state="normal",
                    text="▶ START SCANNING",
                    bg=scan_button.base,
                    highlightbackground=BG
                )

                set_status("done")

                trigger_lightning(True)

            elif event == "error":

                scanning = False

                scan_button.config(
                    state="normal",
                    text="▶ START SCANNING",
                    bg=scan_button.base,
                    highlightbackground=BG
                )

                set_status("error")

                messagebox.showerror(
                    "Scanner Error",
                    data
                )

    except queue.Empty:
        pass

    root.after(80, process_events)


# =====================================================
# PULSE / GLOW ANIMATION
# =====================================================

def animate_pulse():

    global phase

    phase += 0.14 if scanning else 0.08

    t = (math.sin(phase) + 1) / 2
    t2 = (math.sin(phase + 1.5) + 1) / 2
    t3 = (math.sin(phase + 3.0) + 1) / 2

    boost = 1.0 if scanning else 0.6

    # Stat cards: border glow + number glow
    for card, accent, value in stat_cards:

        card.config(
            highlightbackground=blend(BORDER, accent, t * 0.85)
        )

        value.config(
            fg=blend(accent, "#FFFFFF", t * 0.35)
        )

    # Panels ka neon glow
    config.config(
        highlightbackground=blend(BORDER, CYAN, t2 * 0.6)
    )

    results_panel.config(
        highlightbackground=blend(BORDER, CYAN, t3 * 0.75 * boost)
    )

    config_title.config(fg=blend(CYAN, "#FFFFFF", t2 * 0.45))
    results_title.config(fg=blend(CYAN, "#FFFFFF", t3 * 0.45))

    # Scan button scanning ke waqt glow karta hai
    if scanning:

        scan_button.config(
            highlightbackground=blend("#0B4A68", CYAN, t)
        )

    # Progress bar glow
    style.configure(
        "Neon.Horizontal.TProgressbar",
        background=blend(BLUE, CYAN, t),
        lightcolor=blend(BLUE, "#BFFBFF", t)
    )

    # Logo pulse (bijli ke waqt white flash)
    flash = bolt_life / 9 if bolt_life > 0 else 0

    logo.config(
        fg=blend(blend("#009BCB", CYAN, t), "#FFFFFF", flash)
    )

    live_label.config(fg=blend(GREEN, PANEL, 0.6 * (1 - t)))

    # Table ki rows breathe karti hain (sab OPEN rows ek saath glow)
    result_table.tag_configure(
        "open",
        foreground=blend(GREEN, "#B8FFE6", t),
        background=blend("#102B29", "#17493F", t)
    )

    result_table.tag_configure(
        "closed",
        foreground=blend(RED, "#FF9DB3", t),
        background=blend(PANEL, "#1C1624", t)
    )

    result_table.tag_configure(
        "error",
        foreground=blend(ORANGE, "#FFE3B0", t),
        background=blend(PANEL, "#241E14", t)
    )

    # Status text
    text, base_color = STATUS_INFO[status_mode]

    if status_mode == "scanning":
        text = text + "." * (int(phase * 1.2) % 4)

    status_label.config(
        text=text,
        fg=blend(base_color, BG, 0.5 * (1 - t))
    )

    root.after(50, animate_pulse)


# =====================================================
# TYPING SUBTITLE + LOGO GLITCH + FADE-IN
# =====================================================

def type_subtitle(i=0):

    if i <= len(SUBTITLE_TEXT):

        subtitle.config(text=SUBTITLE_TEXT[:i] + "█")
        root.after(55, lambda: type_subtitle(i + 1))

    else:

        blink_cursor(True)


def blink_cursor(on):

    subtitle.config(text=SUBTITLE_TEXT + ("█" if on else " "))
    root.after(500, lambda: blink_cursor(not on))


def glitch_logo():

    if random.random() < 0.7:

        chars = list(LOGO_TEXT)
        # Index 2 se aakhri letter tak (◈ aur space ko chhor kar)
        chars[random.randint(2, len(chars) - 1)] = random.choice("#@$%&01<>/")

        logo.config(text="".join(chars))

        root.after(
            120,
            lambda: logo.config(text=LOGO_TEXT)
        )

    root.after(random.randint(2500, 5000), glitch_logo)


def fade_in(alpha=0.0):

    try:
        root.attributes("-alpha", min(alpha, 1.0))
    except tk.TclError:
        return

    if alpha < 1.0:
        root.after(20, lambda: fade_in(alpha + 0.06))


# =====================================================
# FOOTER
# =====================================================

footer = tk.Label(
    container,
    text="SENTRIX 2.0  |  NETWORK INTELLIGENCE  |  LOCALHOST MODE",
    bg=BG,
    fg=MUTED,
    font=("Consolas", 9)
)

footer.pack(pady=8)

# =====================================================
# START ANIMATIONS
# =====================================================

root.after(80, process_events)
root.after(100, animate_led)
root.after(100, animate_particles)
root.after(100, animate_radar)
root.after(100, animate_pulse)
root.after(100, animate_rows)
root.after(100, tick_counters)
root.after(300, type_subtitle)
root.after(1500, trigger_lightning, True)
root.after(5000, random_lightning)
root.after(3000, glitch_logo)
root.after(50, fade_in)

# =====================================================
# RUN APPLICATION
# =====================================================

root.mainloop()
