import tkinter as tk
from tkinter import filedialog, messagebox
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import json

# ------------------------------
# Default settings
# ------------------------------
DEFAULTS = {
    "Z_HEIGHT": 10,
    "AREA_X": 70,
    "AREA_Y": 40,
    "STEP": 10,
    "ZIGZAGS": 5,
    "SPEED": 5000,
    "BED_TEMP": 35,
    "SUB_W": 50,
    "SUB_H": 20,
    "SPRAY_WIDTH": 5,
    "SPRAY_ON": False,
    "MODO": 0,
    "BED_X": 220,
    "BED_Y": 220
}


# ------------------------------
# Função que GARANTE movimento sem diagonal (para movimentos críticos)
# ------------------------------
def mover_seguro(gcode, add_point, current_x, current_y, target_x, target_y, speed):
    """
    Move de (current_x, current_y) para (target_x, target_y)
    SEMPRE em dois movimentos: primeiro vertical, depois horizontal
    """
    # Primeiro: move VERTICAL (só Y muda)
    if abs(target_y - current_y) > 0.001:
        gcode.append(f"G1 X{current_x:.2f} Y{target_y:.2f} F{speed}")
        add_point(current_x, target_y)
        current_y = target_y

    # Segundo: move HORIZONTAL (só X muda)
    if abs(target_x - current_x) > 0.001:
        gcode.append(f"G1 X{target_x:.2f} Y{current_y:.2f} F{speed}")
        add_point(target_x, current_y)
        current_x = target_x

    return current_x, current_y


# ------------------------------
# Função que permite movimento diagonal (APENAS para entrada)
# ------------------------------
def mover_diagonal(gcode, add_point, current_x, current_y, target_x, target_y, speed):
    """
    Move de (current_x, current_y) para (target_x, target_y)
    em UM ÚNICO movimento diagonal (permitido apenas para entrada)
    """
    if abs(target_x - current_x) > 0.001 or abs(target_y - current_y) > 0.001:
        gcode.append(f"G1 X{target_x:.2f} Y{target_y:.2f} F{speed}")
        add_point(target_x, target_y)
        return target_x, target_y
    return current_x, current_y


# ------------------------------
# Function to calculate G-code and coordinates
# ------------------------------
def calcular_gcode_e_plot():
    try:
        Z_HEIGHT = float(z_height_spin.get()) - float(z_safe_entry.get())
        Z_SAFE = float(z_safe_entry.get())

        AREA_X = float(area_x_entry.get())
        AREA_Y = float(area_y_entry.get())
        STEP = float(step_entry.get())
        SPEED = int(speed_entry.get())
        ZIGZAGS = int(zigzags_entry.get())
        BED_TEMP = int(bed_temp_entry.get())
        TEST_LINE_ON = test_line_var.get() == 1

        SUB_W = float(substrate_w_entry.get())
        SUB_H = float(substrate_h_entry.get())

        SPRAY_WIDTH = float(spray_width_entry.get())
        SPRAY_ON = spray_var.get() == 1

        BED_X = float(bed_x_entry.get())
        BED_Y = float(bed_y_entry.get())

        SUB_X = (BED_X - SUB_W) / 2
        SUB_Y = (BED_Y - SUB_H) / 2

        if AREA_X > BED_X or AREA_Y > BED_Y:
            messagebox.showerror("Erro", "Area larger than the available bed!")
            return None, None, None, None, None, None
        if STEP <= 0 or SPEED <= 0 or ZIGZAGS <= 0:
            messagebox.showerror("Erro", "Step, velocity, and number of zigzags must be positive!")
            return None, None, None, None, None, None

        start_x = SUB_X + (SUB_W - AREA_X) / 2
        end_x = start_x + AREA_X
        start_y = SUB_Y + (SUB_H - AREA_Y) / 2
        end_y = start_y + AREA_Y

        test_line_coords = None

        if TEST_LINE_ON:
            OFFSET_TEST = 20
            test_line_y = max(start_y - OFFSET_TEST, 0)
            test_line_coords = ([start_x, end_x], [test_line_y, test_line_y])

        gcode = []
        gcode.append("; Zigue-Zague QUADRADO Spray Coating")
        gcode.append(
            f"; Z_HEIGHT={Z_HEIGHT}mm  AREA_X={AREA_X}mm  AREA_Y={AREA_Y}mm  STEP={STEP}mm  SPEED={SPEED}mm/min  ZIGZAGS={ZIGZAGS}  BED_TEMP={BED_TEMP}C")
        gcode.append("G90 ; Absolute coordinates")
        gcode.append("G92 X0 Y0 Z0 ; Reset safe starting position")
        gcode.append(f"M140 S{BED_TEMP}")
        gcode.append(f"M190 S{BED_TEMP}")
        gcode.append("M302 S0")
        gcode.append(f"G1 Z{Z_HEIGHT:.2f} F600")

        plot_x, plot_y = [], []
        y_passes, x_passes = [], []
        total_distance = 0.0

        def add_point(x, y):
            nonlocal total_distance
            plot_x.append(x)
            plot_y.append(y)
            if len(plot_x) > 1:
                dx = plot_x[-1] - plot_x[-2]
                dy = plot_y[-1] - plot_y[-2]
                total_distance += (dx ** 2 + dy ** 2) ** 0.5

        # ============================================================
        # LINHA DE TESTE - com diagonal APENAS na entrada
        # ============================================================
        current_x = 0
        current_y = 0

        if TEST_LINE_ON:
            gcode.append("; Test line")

            # DIAGONAL PERMITIDA: da origem para o início da linha de teste
            current_x, current_y = mover_diagonal(gcode, add_point, current_x, current_y, start_x, test_line_y, SPEED)

            if SPRAY_ON:
                gcode.append("M106")

            # A partir daqui, movimentos seguros (sem diagonal)
            # Move horizontalmente para o fim (já está no Y correto)
            current_x, current_y = mover_seguro(gcode, add_point, current_x, current_y, end_x, test_line_y, SPEED)

            if SPRAY_ON:
                gcode.append("M107")

            # Transição para o início do zigzag (movimento seguro)
            current_x, current_y = mover_seguro(gcode, add_point, current_x, current_y, start_x, start_y, SPEED)

        else:
            # Vai direto para o início do zigzag (movimento seguro)
            current_x, current_y = mover_seguro(gcode, add_point, current_x, current_y, start_x, start_y, SPEED)

        # ============================================================
        # ZIGZAG - sem diagonais (movimentos seguros)
        # ============================================================

        for zig in range(ZIGZAGS):
            if zig % 2 == 0:  # Passadas HORIZONTAIS (varre Y)
                y = start_y
                go_right = True

                while y <= end_y + 1e-9:
                    target_x = end_x if go_right else start_x

                    # Move para a linha Y (se necessário)
                    if abs(y - current_y) > 0.001:
                        current_x, current_y = mover_seguro(gcode, add_point, current_x, current_y, current_x, y, SPEED)

                    # Move horizontalmente na linha
                    current_x, current_y = mover_seguro(gcode, add_point, current_x, current_y, target_x, y, SPEED)

                    y_passes.append(y)
                    y += STEP
                    go_right = not go_right

            else:  # Passadas VERTICAIS (varre X)
                x = start_x
                go_up = True

                while x <= end_x + 1e-9:
                    target_y = end_y if go_up else start_y

                    # Move para a coluna X (se necessário)
                    if abs(x - current_x) > 0.001:
                        current_x, current_y = mover_seguro(gcode, add_point, current_x, current_y, x, current_y, SPEED)

                    # Move verticalmente na coluna
                    current_x, current_y = mover_seguro(gcode, add_point, current_x, current_y, x, target_y, SPEED)

                    x_passes.append(x)
                    x += STEP
                    go_up = not go_up

        # ============================================================
        # FIM DO ZIGZAG - retorno à origem (movimento seguro)
        # ============================================================

        gcode.append(f"G1 Z0.0 F600 ; Lower to substrate or work height")
        gcode.append(f"G1 Z{Z_SAFE:.2f} F600 ; Raise to safe height")

        # Retorno à origem usando a função segura
        current_x, current_y = mover_seguro(gcode, add_point, current_x, current_y, 0, 0, SPEED)

        gcode.append("M84 ; motores off")

        time_minutes = total_distance / float(SPEED) if SPEED > 0 else 0.0
        return gcode, (plot_x, plot_y, y_passes, x_passes), (SUB_X, SUB_Y, SUB_W, SUB_H), (
            SPRAY_WIDTH, SPRAY_ON), time_minutes, test_line_coords

    except ValueError:
        messagebox.showerror("Erro", "Insira valores numéricos válidos!")
        return None, None, None, None, None, None


# --- Função para garantir Z_HEIGHT >= Z_SAFE ---
def corrigir_z_height(*args):
    try:
        z_h = float(z_height_spin.get())
        z_s = float(z_safe_entry.get())
        if z_h < z_s:
            z_height_spin.delete(0, tk.END)
            z_height_spin.insert(0, str(z_s))
    except ValueError:
        pass


# ------------------------------
# Funções GUI
# ------------------------------
def gerar_gcode():
    result = calcular_gcode_e_plot()
    if result[0] is None:
        return
    gcode, _, _, _, time_minutes, _ = result
    output_file = filedialog.asksaveasfilename(defaultextension=".gcode",
                                               filetypes=[("G-code files", "*.gcode")])
    if output_file:
        with open(output_file, "w") as f:
            f.write("\n".join(gcode))
        messagebox.showinfo("Sucesso",
                            f"G-code salvo em:\n{output_file}\n\n"
                            f"Estimated time: {time_minutes:.2f} min")


def salvar_padrao():
    data = {}

    for key, widget in FIELDS.items():
        data[key] = widget.get()

    data["SPRAY_ON"] = spray_var.get()
    data["TEST_LINE_ON"] = test_line_var.get()

    arquivo = filedialog.asksaveasfilename(
        defaultextension=".json",
        filetypes=[("Preset (*.json)", "*.json")]
    )

    if not arquivo:
        return

    with open(arquivo, "w") as f:
        json.dump(data, f, indent=4)

    messagebox.showinfo("Sucesso", "Padrão salvo com sucesso.")


def carregar_padrao():
    arquivo = filedialog.askopenfilename(
        filetypes=[("Preset (*.json)", "*.json")]
    )

    if not arquivo:
        return

    with open(arquivo, "r") as f:
        data = json.load(f)

    for key, widget in FIELDS.items():
        if key in data:
            widget.delete(0, tk.END)
            widget.insert(0, data[key])

    if "SPRAY_ON" in data:
        spray_var.set(data["SPRAY_ON"])

    if "TEST_LINE_ON" in data:
        test_line_var.set(data["TEST_LINE_ON"])

    atualizar_grafico()


def atualizar_grafico():
    result = calcular_gcode_e_plot()

    if result[0] is None:
        return
    _, plot_data, substrate, spray_info, time_minutes, test_line_coords = result
    plot_x, plot_y, y_passes, x_passes = plot_data
    SUB_X, SUB_Y, SUB_W, SUB_H = substrate
    SPRAY_WIDTH, SPRAY_ON = spray_info

    test_x = test_y = None
    if test_line_coords is not None:
        test_x, test_y = test_line_coords

    ax_xy.clear()
    ax_xy.add_patch(Rectangle((SUB_X, SUB_Y), SUB_W, SUB_H,
                              linewidth=3, edgecolor='red', facecolor='none', linestyle='--',
                              label='Substrate boundaries'))

    if SPRAY_ON and SPRAY_WIDTH > 0:
        for yline in y_passes:
            ax_xy.fill_between([SUB_X, SUB_X + SUB_W],
                               yline - SPRAY_WIDTH / 2, yline + SPRAY_WIDTH / 2,
                               color='lightblue', alpha=0.35)
        for xline in x_passes:
            ax_xy.fill_betweenx([SUB_Y, SUB_Y + SUB_H],
                                xline - SPRAY_WIDTH / 2, xline + SPRAY_WIDTH / 2,
                                color='lightgreen', alpha=0.35)

    if test_line_coords is not None:
        ax_xy.plot(test_x, test_y, linestyle='--', linewidth=2, label='Test line')

    zig_x_x, zig_x_y = [], []
    zig_y_x, zig_y_y = [], []

    for i in range(1, len(plot_x)):
        x1, y1 = plot_x[i - 1], plot_y[i - 1]
        x2, y2 = plot_x[i], plot_y[i]

        if abs(y2 - y1) < 1e-8:
            zig_x_x.extend([x1, x2, None])
            zig_x_y.extend([y1, y2, None])
        elif abs(x2 - x1) < 1e-8:
            zig_y_x.extend([x1, x2, None])
            zig_y_y.extend([y1, y2, None])

    if zig_x_x: ax_xy.plot(zig_x_x, zig_x_y, color='blue', linewidth=1, label='Horizontal')
    if zig_y_x: ax_xy.plot(zig_y_x, zig_y_y, color='green', linewidth=1, label='Vertical')
    ax_xy.plot(plot_x, plot_y, marker='o', linestyle='None', markersize=3, alpha=0.5)

    ax_xy.set_title(f"Spray Movement - Plane x-y")
    ax_xy.set_xlabel("X (mm)")
    ax_xy.set_ylabel("Y (mm)")

    BED_X = float(bed_x_entry.get())
    BED_Y = float(bed_y_entry.get())

    ax_xy.set_xlim(0, BED_X)
    ax_xy.set_ylim(0, BED_Y)

    ax_xy.grid(True)
    ax_xy.set_aspect('equal', adjustable='box')
    ax_xy.legend(loc='upper left')
    ax_xy.text(BED_X * 0.95, BED_Y * 0.95, f"Estimated time: {time_minutes:.2f} min",
               horizontalalignment='right', verticalalignment='top',
               fontsize=10, color='black', bbox=dict(facecolor='white', alpha=0.6))

    ax_z.clear()

    SUB_THICK = float(substrate_thickness_entry.get())
    Z_HEIGHT = float(z_height_spin.get())
    Z_SAFE = float(z_safe_entry.get())

    if SUB_THICK > Z_HEIGHT:
        SUB_THICK = Z_HEIGHT - 1

    ax_z.add_patch(Rectangle((0, 0), SUB_W, SUB_THICK, linewidth=2, edgecolor='black',
                             facecolor='gray', alpha=0.5, label='Substrate Thickness'))

    bico_x = SUB_W / 2
    bico_size = 5
    ax_z.add_patch(plt.Polygon([[bico_x - bico_size, Z_HEIGHT + bico_size],
                                [bico_x + bico_size, Z_HEIGHT + bico_size],
                                [bico_x, Z_HEIGHT]], closed=True, color='purple', label='Nozzle'))

    if SPRAY_ON and SPRAY_WIDTH > 0:
        spray_x = SUB_W / 2
        spray_z_top = Z_HEIGHT
        spray_z_bottom = 0
        half_width = SPRAY_WIDTH / 2

        ax_z.add_patch(plt.Polygon(
            [
                [spray_x - half_width, spray_z_bottom],
                [spray_x + half_width, spray_z_bottom],
                [spray_x, spray_z_top]
            ],
            closed=True,
            facecolor='lightblue',
            edgecolor='blue',
            linewidth=2,
            alpha=0.3,
            label='Spray'
        ))

    ax_z.hlines(Z_SAFE, 0, SUB_W, colors='brown', linestyles='--', linewidth=2, label='Safe height')

    ax_z.set_xlim(0, SUB_W)
    ax_z.set_ylim(0, max(Z_HEIGHT + 10, SUB_H + 10))
    ax_z.set_xlabel("X (mm)")
    ax_z.set_ylabel("Z (mm)")
    ax_z.set_title("Side view - Plane x-z")
    ax_z.grid(True)
    ax_z.legend(loc='upper right')

    canvas.draw()


# ------------------------------
# Interface Tkinter
# ------------------------------
root = tk.Tk()
root.title("2D SprayPath")
root.geometry("1000x800")

menubar = tk.Menu(root)
help_menu = tk.Menu(menubar, tearoff=0)
help_menu.add_command(label="About the software", command=lambda: messagebox.showinfo(
    "About the software",
    "2D SprayPath\nCreated by Paulo Henrique Eleuterio Falsetti and Prof. Dr. Carlos Henrique da Silva Santos"))
menubar.add_cascade(label="Help", menu=help_menu)
root.config(menu=menubar)

param_frame = tk.Frame(root)
param_frame.pack(side=tk.LEFT, padx=10, pady=10, fill=tk.Y)


def criar_campo(label_text, default_value, row):
    tk.Label(param_frame, text=label_text).grid(row=row, column=0, sticky='w', pady=5)
    entry = tk.Entry(param_frame)
    entry.grid(row=row, column=1, pady=5)
    entry.insert(0, str(default_value))
    return entry


current_row = 0

# Grupo Nozzle
tk.Label(param_frame, text="Nozzle", font=("Arial", 10, "bold")).grid(row=current_row, column=0, columnspan=2,
                                                                      pady=(10, 5))
current_row += 1
tk.Frame(param_frame, height=2, bg="black").grid(row=current_row, column=0, columnspan=2, sticky="we", pady=(0, 5))
current_row += 1

tk.Label(param_frame, text="Nozzle Height (mm)").grid(row=current_row, column=0, sticky='w', pady=5)
z_height_spin = tk.Spinbox(param_frame, from_=5, to=200, increment=1, width=5)
z_height_spin.grid(row=current_row, column=1, pady=5)
z_height_spin.delete(0, "end")
z_height_spin.insert(0, str(DEFAULTS["Z_HEIGHT"]))
current_row += 1

z_safe_entry = criar_campo("Safety height nozzle (mm)", 5, current_row)
current_row += 1

z_height_spin.bind("<FocusOut>", corrigir_z_height)
z_safe_entry.bind("<FocusOut>", corrigir_z_height)

# Grupo Zigzag Pattern
tk.Label(param_frame, text="Zigzag Pattern", font=("Arial", 10, "bold")).grid(row=current_row, column=0, columnspan=2,
                                                                              pady=(10, 5))
current_row += 1
tk.Frame(param_frame, height=2, bg="black").grid(row=current_row, column=0, columnspan=2, sticky="we", pady=(0, 5))
current_row += 1

area_x_entry = criar_campo("Scan area - Width (x) (mm)", DEFAULTS["AREA_X"], current_row)
current_row += 1
area_y_entry = criar_campo("Scan area - Length (y) (mm)", DEFAULTS["AREA_Y"], current_row)
current_row += 1
step_entry = criar_campo("Step (mm)", DEFAULTS["STEP"], current_row)
current_row += 1
zigzags_entry = criar_campo("Number of Repetitions", DEFAULTS["ZIGZAGS"], current_row)
current_row += 1
speed_entry = criar_campo("Velocity (mm/min)", DEFAULTS["SPEED"], current_row)
current_row += 1
spray_width_entry = criar_campo("Spray Width (mm)", DEFAULTS["SPRAY_WIDTH"], current_row)
current_row += 1
spray_var = tk.IntVar(value=1 if DEFAULTS["SPRAY_ON"] else 0)
test_line_var = tk.IntVar(value=1)
spray_check = tk.Checkbutton(param_frame, text="Show spray", variable=spray_var)
spray_check.grid(row=current_row, column=0, columnspan=2, pady=5)
current_row += 1

test_line_check = tk.Checkbutton(param_frame, text="Include test line", variable=test_line_var)
test_line_check.grid(row=current_row, column=0, columnspan=2, pady=5)
current_row += 1

# Grupo Substrate
tk.Label(param_frame, text="Substrate", font=("Arial", 10, "bold")).grid(row=current_row, column=0, columnspan=2,
                                                                         pady=(10, 5))
current_row += 1
tk.Frame(param_frame, height=2, bg="black").grid(row=current_row, column=0, columnspan=2, sticky="we", pady=(0, 5))
current_row += 1

substrate_w_entry = criar_campo("Substrate - Width (x) (mm)", DEFAULTS["SUB_W"], current_row)
current_row += 1
substrate_h_entry = criar_campo("Substrate - Length (y) (mm)", DEFAULTS["SUB_H"], current_row)
current_row += 1
substrate_thickness_entry = criar_campo("Substrate - Thickness (z) (mm)", 2, current_row)
substrate_thickness_entry.bind("<FocusOut>", lambda event: atualizar_grafico())
current_row += 1

# Grupo Bed
tk.Label(param_frame, text="Bed", font=("Arial", 10, "bold")).grid(row=current_row, column=0, columnspan=2,
                                                                   pady=(10, 5))
current_row += 1
tk.Frame(param_frame, height=2, bg="black").grid(row=current_row, column=0, columnspan=2, sticky="we", pady=(0, 5))
current_row += 1

bed_x_entry = criar_campo("Bed - Width (x) (mm)", DEFAULTS["BED_X"], current_row)
current_row += 1
bed_y_entry = criar_campo("Bed - Length (y) (mm)", DEFAULTS["BED_Y"], current_row)
current_row += 1
bed_temp_entry = criar_campo("Bed Temp. (°C)", DEFAULTS["BED_TEMP"], current_row)
current_row += 1

atualizar_btn = tk.Button(param_frame, text="Update Chart", command=atualizar_grafico, bg="blue", fg="white")
atualizar_btn.grid(row=current_row, column=0, columnspan=2, pady=10)
current_row += 1

gerar_btn = tk.Button(param_frame, text="Generate G-code", command=gerar_gcode, bg="green", fg="white")
gerar_btn.grid(row=current_row, column=0, columnspan=2, pady=10)
current_row += 1

salvar_btn = tk.Button(param_frame, text="Save Parameters", command=salvar_padrao)
salvar_btn.grid(row=current_row, column=0, columnspan=2, pady=5)
current_row += 1

carregar_btn = tk.Button(param_frame, text="Load Parameters", command=carregar_padrao)
carregar_btn.grid(row=current_row, column=0, columnspan=2, pady=5)
current_row += 1

FIELDS = {
    "Z_HEIGHT": z_height_spin,
    "AREA_X": area_x_entry,
    "AREA_Y": area_y_entry,
    "STEP": step_entry,
    "ZIGZAGS": zigzags_entry,
    "SPEED": speed_entry,
    "BED_TEMP": bed_temp_entry,
    "SUB_W": substrate_w_entry,
    "SUB_H": substrate_h_entry,
    "SPRAY_WIDTH": spray_width_entry,
    "BED_X": bed_x_entry,
    "BED_Y": bed_y_entry
}

fig, (ax_xy, ax_z) = plt.subplots(1, 2, figsize=(12, 6))
canvas = FigureCanvasTkAgg(fig, master=root)
canvas.get_tk_widget().pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

ax_xy.set_title("Spray Movement - Plane x-y")
ax_xy.set_xlim(0, DEFAULTS["BED_X"])
ax_xy.set_ylim(0, DEFAULTS["BED_Y"])
ax_xy.set_xlabel("X (mm)")
ax_xy.set_ylabel("Y (mm)")
ax_xy.grid(True)
ax_xy.set_aspect('equal', adjustable='box')

canvas.draw()
root.mainloop()