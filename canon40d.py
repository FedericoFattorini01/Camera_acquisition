import gphoto2 as gp

OUTPUT_FILE = "canon_40d_options.txt"

camera = gp.Camera()
righe = []

try:
    camera.init()
    config = camera.get_config()

    pila = [config]
    while pila:
        widget = pila.pop()
        tipo = widget.get_type()

        if tipo in (gp.GP_WIDGET_SECTION, gp.GP_WIDGET_WINDOW):
            for i in range(widget.count_children() - 1, -1, -1):
                pila.append(widget.get_child(i))
        elif tipo in (gp.GP_WIDGET_RADIO, gp.GP_WIDGET_MENU):
            try:
                num_scelte = widget.count_choices()
            except gp.GPhoto2Error:
                continue

            if num_scelte > 0:
                righe.append(f"PARAMETRO: {widget.get_name()}")
                for j in range(num_scelte):
                    righe.append(f"  - {widget.get_choice(j)}")
                righe.append("")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(righe).strip() + "\n")

    num_parametri = sum(1 for r in righe if r.startswith("PARAMETRO: "))
    print(f"Fatto! Estratti {num_parametri} parametri in '{OUTPUT_FILE}'.")
finally:
    camera.exit()