import os
import time
import random
import re
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as patches

os.makedirs("Resultados", exist_ok=True)

# ===================== CONFIGURACIÓN =====================
SEGMENTO_OBJETIVO = "PTC"
MUEBLE_OBJETIVO = "CF"
PLANOGRUPO_OBJETIVO = "Refrescos"

CHAROLAS_POR_ESTANTE = 8
ESPACIO_ENTRE_PRODUCTOS = 1.0

RUTA_MUEBLES = "Bases de datos/Caso de estudio TEC.xlsx"
RUTA_PRODUCTOS = "Bases de datos/oxxo_1.csv"
RUTA_EJEMPLO_PLANOGRAMA = "Bases de datos/ejemplo_planograma.csv"


# ===================== FUNCIONES DE CARGA =====================
def leer_csv_seguro(ruta):
    try:
        return pd.read_csv(ruta, encoding="utf-8-sig")
    except UnicodeDecodeError:
        return pd.read_csv(ruta, encoding="latin1")


def limpiar_columnas(df):
    df.columns = (
        df.columns.astype(str)
        .str.replace("ï»¿", "", regex=False)
        .str.replace("\ufeff", "", regex=False)
        .str.strip()
    )
    return df


def normalizar_codigo(valor):
    if pd.isna(valor):
        return ""
    texto = str(valor).strip()
    if texto.endswith(".0"):
        texto = texto[:-2]
    return texto


def acortar_nombre(nombre, max_largo=18):
    nombre = str(nombre)

    reemplazos = {
        "Refresco": "",
        "refresco": "",
        "Botella": "",
        "botella": "",
        "Retornable": "Ret",
        "retornable": "Ret",
        "No Retornable": "NR",
        "no retornable": "NR",
        "Mililitros": "ml",
        "mililitros": "ml"
    }

    for viejo, nuevo in reemplazos.items():
        nombre = nombre.replace(viejo, nuevo)

    nombre = " ".join(nombre.split())

    if len(nombre) > max_largo:
        nombre = nombre[:max_largo] + "..."

    return nombre


def detectar_pesado(nombre):
    nombre = str(nombre).lower().replace(" ", "")

    patrones = [
        "1.75", "1.75l", "1.75lt",
        "2l", "2.0l", "2lt", "2.0lt",
        "2.5", "2.5l", "2.5lt",
        "3l", "3.0l", "3lt", "3.0lt",
        "litro", "litros"
    ]

    return any(p in nombre for p in patrones)


# ===================== CARGA DE DATOS =====================
inicio_total = time.perf_counter()

df_muebles = pd.read_excel(RUTA_MUEBLES)
df_productos = leer_csv_seguro(RUTA_PRODUCTOS)

df_muebles = limpiar_columnas(df_muebles)
df_productos = limpiar_columnas(df_productos)

if os.path.exists(RUTA_EJEMPLO_PLANOGRAMA):
    df_ejemplo = leer_csv_seguro(RUTA_EJEMPLO_PLANOGRAMA)
    df_ejemplo = limpiar_columnas(df_ejemplo)

    if "ITEM" in df_ejemplo.columns and "ITEM_DESC" in df_ejemplo.columns:
        df_ejemplo["ITEM_KEY"] = df_ejemplo["ITEM"].apply(normalizar_codigo)
        nombre_producto_ejemplo = (
            df_ejemplo
            .drop_duplicates(subset=["ITEM_KEY"])
            .set_index("ITEM_KEY")["ITEM_DESC"]
            .to_dict()
        )
    else:
        nombre_producto_ejemplo = {}
else:
    nombre_producto_ejemplo = {}


df_prod_filtrado = df_productos[
    (df_productos["SEGMENTO_ID"] == SEGMENTO_OBJETIVO) &
    (df_productos["MUEBLE_ID"] == MUEBLE_OBJETIVO) &
    (df_productos["PLANOGRUPO"] == PLANOGRUPO_OBJETIVO)
].copy()

df_mueb_filtrado = df_muebles[
    (df_muebles["MUEBLE_ID"] == MUEBLE_OBJETIVO) &
    (df_muebles["PLANOGRUPO"] == PLANOGRUPO_OBJETIVO)
].copy()

if df_prod_filtrado.empty:
    raise ValueError("No hay productos para esa combinación.")

if df_mueb_filtrado.empty:
    raise ValueError("No hay charolas para ese mueble y planogrupo.")


# ===================== PARÁMETROS BASE =====================
lista_productos = df_prod_filtrado["UPC_CVE"].unique().tolist()
lista_estantes = sorted(df_mueb_filtrado["CHAROLA"].unique().tolist())

grupos_estantes_reales = [
    lista_estantes[i:i + CHAROLAS_POR_ESTANTE]
    for i in range(0, len(lista_estantes), CHAROLAS_POR_ESTANTE)
]

# Pesados permitidos en las últimas 2 charolas de cada estante
charolas_pesados_permitidas = []

for grupo in grupos_estantes_reales:
    charolas_pesados_permitidas.extend(grupo[-2:])

print("Charolas permitidas para productos pesados:", charolas_pesados_permitidas)

t = {}
E = {}
w = {}
nombre_producto = {}

for _, row in df_prod_filtrado.drop_duplicates(subset=["UPC_CVE"]).iterrows():
    upc = row["UPC_CVE"]
    upc_key = normalizar_codigo(upc)

    t[upc] = float(row["ANCHO"])
    E[upc] = int(row["NUM_FRENTES"])
    w[upc] = int(row["NUM_FRENTES"])

    if upc_key in nombre_producto_ejemplo:
        nombre_producto[upc] = acortar_nombre(nombre_producto_ejemplo[upc_key])
    elif "ITEM_DESC" in df_prod_filtrado.columns:
        nombre_producto[upc] = acortar_nombre(row.get("ITEM_DESC", f"UPC {str(upc)[-4:]}"))
    else:
        nombre_producto[upc] = f"UPC {str(upc)[-4:]}"

es_pesado = {
    upc: detectar_pesado(nombre_producto[upc])
    for upc in lista_productos
}

print("Productos pesados detectados:", sum(es_pesado.values()))

# Capacidad por charola
T_inicial = {}

for _, row in df_mueb_filtrado.drop_duplicates(subset=["CHAROLA"]).iterrows():
    ch = int(row["CHAROLA"])
    T_inicial[ch] = float(str(row["Width"]).replace(",", "."))

# Geometría de charolas
geom_charolas = {}

for _, row in df_mueb_filtrado.drop_duplicates(subset=["CHAROLA"]).iterrows():
    ch = int(row["CHAROLA"])
    geom_charolas[ch] = {
        "X_BASE": float(row["X"]),
        "Y_BASE": float(row["Y"]),
        "WIDTH": float(str(row["Width"]).replace(",", ".")),
        "HEIGHT": float(str(row["Height"]).replace(",", "."))
    }


def analizar_estructura_modelo():
    num_productos = len(lista_productos)
    num_charolas = len(lista_estantes)
    
    # 1. Nodos (Grafo Bipartito: Productos + Charolas)
    nodos = num_productos + num_charolas
    
    # 2. Arcos (Relaciones potenciales de asignación)
    arcos = num_productos * num_charolas
    
    # 3. Variables de decisión consideradas (Asignación x_ij de frentes)
    variables = num_productos * num_charolas
    
    # 4. Parámetros calculados
    # Parámetros indexados por producto: t, E, w (3 por producto)
    # Parámetros indexados por charola: T_inicial (1 por charola) y geometría (4 por charola)
    parametros_dinamicos = (num_productos * 3) + (num_charolas * 1) + (num_charolas * 4)
    parametros_globales = 6  # CHAROLAS_POR_ESTANTE, UMBRAL_GRANDE, ESPACIO_ENTRE_PRODUCTOS + 3 multiplicadores visibilidad
    total_parametros = parametros_dinamicos + parametros_globales
    
    df_metricas = pd.DataFrame([
        {"MÉTRICA": "Número de productos únicos (|P|)", "VALOR": num_productos},
        {"MÉTRICA": "Número de charolas únicas (|C|)", "VALOR": num_charolas},
        {"MÉTRICA": "Número de NODOS (|P| + |C|)", "VALOR": nodos},
        {"MÉTRICA": "Número de ARCOS (|P| * |C|)", "VALOR": arcos},
        {"MÉTRICA": "Número de VARIABLES consideradas", "VALOR": variables},
        {"MÉTRICA": "Número de PARÁMETROS totales", "VALOR": total_parametros}
    ])
    
    df_metricas.to_csv("Resultados/metricas_modelo.csv", index=False, encoding="utf-8-sig")
    return df_metricas


# ===================== FUNCIONES AUXILIARES =====================
def multiplicador_visibilidad(charola):
    posicion = (charola - 1) % CHAROLAS_POR_ESTANTE + 1

    if posicion in [4, 5]:
        return 1.10
    elif posicion in [1, 8]:
        return 0.90
    else:
        return 1.00


def uso_charola(solucion, charola):
    productos = [
        (i, c)
        for (i, j), c in solucion.items()
        if j == charola and c > 0
    ]

    ancho_productos = sum(t[i] * c for i, c in productos)
    espacios = max(0, len(productos) - 1) * ESPACIO_ENTRE_PRODUCTOS

    return ancho_productos + espacios


# ===================== ABC =====================
def construir_solucion_aleatoria():
    solucion = {(i, j): 0 for i in lista_productos for j in lista_estantes}
    unidades_restantes = E.copy()

    uso_actual = {j: 0.0 for j in lista_estantes}
    productos_en_charola = {j: set() for j in lista_estantes}

    orden = lista_productos * max(E.values())
    random.shuffle(orden)

    for i in orden:
        if unidades_restantes[i] <= 0:
            continue

        estantes_validos = []

        for j in lista_estantes:

            # Restricción: productos pesados solo abajo de cada estante
            if es_pesado[i] and j not in charolas_pesados_permitidas:
                continue

            if uso_actual[j] == 0 or i in productos_en_charola[j]:
                espacio_extra = 0
            else:
                espacio_extra = ESPACIO_ENTRE_PRODUCTOS

            espacio_requerido = t[i] + espacio_extra

            if uso_actual[j] + espacio_requerido <= T_inicial[j] + 1e-6:
                estantes_validos.append(j)

        if estantes_validos:
            j = random.choice(estantes_validos)

            if uso_actual[j] == 0 or i in productos_en_charola[j]:
                espacio_extra = 0
            else:
                espacio_extra = ESPACIO_ENTRE_PRODUCTOS

            solucion[(i, j)] += 1
            uso_actual[j] += t[i] + espacio_extra
            productos_en_charola[j].add(i)
            unidades_restantes[i] -= 1

    return solucion


def calcular_ganancia(solucion, num_simulaciones):
    asignados = [
        (i, j, c)
        for (i, j), c in solucion.items()
        if c > 0
    ]

    ganancia_total = 0

    for _ in range(num_simulaciones):
        for i, j, cant_frentes in asignados:
            demanda_simulada = np.random.poisson(w[i])
            venta_real = min(cant_frentes, demanda_simulada)
            ganancia_total += venta_real * multiplicador_visibilidad(j)

    return ganancia_total / num_simulaciones


def vecino(solucion):
    nueva = solucion.copy()

    asignados = [
        (i, j)
        for (i, j), c in nueva.items()
        if c > 0
    ]

    if not asignados:
        return nueva

    i_src, j_src = random.choice(asignados)

    destinos = []

    for j_dst in lista_estantes:
        if j_dst == j_src:
            continue

        # Restricción: productos pesados solo abajo de cada estante
        if es_pesado[i_src] and j_dst not in charolas_pesados_permitidas:
            continue

        uso_dst_actual = uso_charola(nueva, j_dst)
        producto_ya_en_destino = nueva.get((i_src, j_dst), 0) > 0

        if uso_dst_actual == 0 or producto_ya_en_destino:
            espacio_extra = 0
        else:
            espacio_extra = ESPACIO_ENTRE_PRODUCTOS

        uso_dst_nuevo = uso_dst_actual + t[i_src] + espacio_extra

        if uso_dst_nuevo <= T_inicial[j_dst] + 1e-6:
            destinos.append(j_dst)

    if destinos:
        j_dst = random.choice(destinos)
        nueva[(i_src, j_src)] -= 1
        nueva[(i_src, j_dst)] += 1

    return nueva


def ejecutar_abc(
    num_abejas_empleadas=15,
    num_abejas_observadoras=15,
    ciclos=40,
    limite_abandono=10,
    num_simulaciones=50,
    seed=None,
    verbose=True
):
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)

    fuentes = []

    for _ in range(num_abejas_empleadas):
        sol = construir_solucion_aleatoria()
        gan = calcular_ganancia(sol, num_simulaciones)

        fuentes.append({
            "sol": sol,
            "ganancia": gan,
            "intentos": 0
        })

    mejor_solucion_global = {}
    mejor_ganancia_global = -1

    for ciclo in range(ciclos):
        for f in fuentes:
            nueva_sol = vecino(f["sol"])
            nueva_gan = calcular_ganancia(nueva_sol, num_simulaciones)

            if nueva_gan >= f["ganancia"]:
                f["sol"] = nueva_sol
                f["ganancia"] = nueva_gan
                f["intentos"] = 0
            else:
                f["intentos"] += 1

        total_gan = sum(f["ganancia"] for f in fuentes)

        if total_gan > 0:
            probs = [f["ganancia"] / total_gan for f in fuentes]
        else:
            probs = [1 / len(fuentes)] * len(fuentes)

        for _ in range(num_abejas_observadoras):
            f = random.choices(fuentes, weights=probs, k=1)[0]

            nueva_sol = vecino(f["sol"])
            nueva_gan = calcular_ganancia(nueva_sol, num_simulaciones)

            if nueva_gan >= f["ganancia"]:
                f["sol"] = nueva_sol
                f["ganancia"] = nueva_gan
                f["intentos"] = 0
            else:
                f["intentos"] += 1

        for f in fuentes:
            if f["intentos"] >= limite_abandono:
                nueva_sol = construir_solucion_aleatoria()
                nueva_gan = calcular_ganancia(nueva_sol, num_simulaciones)

                f["sol"] = nueva_sol
                f["ganancia"] = nueva_gan
                f["intentos"] = 0

        for f in fuentes:
            if f["ganancia"] > mejor_ganancia_global:
                mejor_ganancia_global = f["ganancia"]
                mejor_solucion_global = f["sol"].copy()

        if verbose:
            print(
                f"Ciclo {ciclo + 1:>3}/{ciclos} | "
                f"Mejor ganancia esperada: {mejor_ganancia_global:.2f}"
            )

    return mejor_solucion_global, mejor_ganancia_global


# ===================== PLANOGRAMA =====================
def solucion_a_planograma(solucion, ganancia_global):
    info_producto = {}

    for _, row in df_prod_filtrado.drop_duplicates(subset=["UPC_CVE"]).iterrows():
        upc = row["UPC_CVE"]

        info_producto[upc] = {
            "SEGMENTO_ID": row["SEGMENTO_ID"],
            "MUEBLE_ID": row["MUEBLE_ID"],
            "PLANOGRUPO_DESC": row["PLANOGRUPO"],
            "TAMANO_DESC": row["TAMAÑO"],
            "DIRECCION_LEGO_ID": row["DIRECCION_LEGO_ID"],
            "ITEM_DESC": nombre_producto.get(upc, row.get("ITEM_DESC", f"UPC {str(upc)[-4:]}"))
        }

    datos_planograma = []

    for j in lista_estantes:
        productos_charola = []

        for i in lista_productos:
            cant = solucion.get((i, j), 0)

            if cant > 0:
                productos_charola.append((i, cant))

        productos_charola = sorted(
            productos_charola,
            key=lambda x: w[x[0]],
            reverse=True
        )

        ubicacion_bandeja = 1
        x_acumulado = 0

        for i, cant in productos_charola:
            info = info_producto[i]
            ancho_total = t[i] * cant

            x_base = geom_charolas[j]["X_BASE"]
            y_base = geom_charolas[j]["Y_BASE"]

            espacio_previo = ESPACIO_ENTRE_PRODUCTOS if ubicacion_bandeja > 1 else 0

            x_inicio = x_base + x_acumulado + espacio_previo
            x_fin = x_inicio + ancho_total

            datos_planograma.append({
                "SEGMENTO_ID": info["SEGMENTO_ID"],
                "MUEBLE_ID": info["MUEBLE_ID"],
                "PLANOGRUPO_DESC": info["PLANOGRUPO_DESC"],
                "TAMANO_DESC": info["TAMANO_DESC"],
                "DIRECCION_LEGO_ID": info["DIRECCION_LEGO_ID"],
                "UPC_CVE": i,
                "ITEM_DESC": info["ITEM_DESC"],
                "NUM_FRENTES": cant,
                "CHAROLA": j,
                "UBICACION_BANDEJA": ubicacion_bandeja,
                "ANCHO": t[i],
                "ESPACIO_OCUPADO_CM": round(ancho_total, 2),
                "X_INICIO": round(x_inicio, 2),
                "X_FIN": round(x_fin, 2),
                "Y": round(y_base, 2),
                "ES_PESADO": es_pesado[i],
                "GANANCIA_ESPERADA_TOTAL": round(ganancia_global, 2)
            })

            ubicacion_bandeja += 1
            x_acumulado = x_fin - x_base

    return pd.DataFrame(datos_planograma)


# ===================== VALIDACIÓN =====================
def validar_planograma(df_planograma):
    print("\nVALIDACIÓN FINAL")

    violaciones_capacidad = 0
    resumen = []

    for j in lista_estantes:
        productos_j = df_planograma[df_planograma["CHAROLA"] == j]

        ancho_productos = (
            productos_j["ANCHO"] *
            productos_j["NUM_FRENTES"]
        ).sum()

        espacios = max(0, len(productos_j) - 1) * ESPACIO_ENTRE_PRODUCTOS
        usado = ancho_productos + espacios
        capacidad = T_inicial[j]

        se_pasa = usado > capacidad + 1e-6

        if se_pasa:
            violaciones_capacidad += 1

        resumen.append({
            "CHAROLA": j,
            "PRODUCTOS_DISTINTOS": len(productos_j),
            "FRENTES": productos_j["NUM_FRENTES"].sum(),
            "ESPACIO_USADO_CM": round(usado, 2),
            "CAPACIDAD_CM": capacidad,
            "ESPACIO_LIBRE_CM": round(capacidad - usado, 2),
            "SE_PASA": se_pasa
        })

        print(f"Charola {j}: {usado:.2f} / {capacidad:.2f} cm")

    violaciones_pesados = df_planograma[
        (df_planograma["ES_PESADO"] == True) &
        (~df_planograma["CHAROLA"].isin(charolas_pesados_permitidas))
    ]

    print("\nViolaciones de capacidad:", violaciones_capacidad)
    print("Productos pesados fuera de zona inferior:", len(violaciones_pesados))

    print("\nRESUMEN FINAL")
    print("Productos distintos usados:", df_planograma["UPC_CVE"].nunique())
    print("Total de frentes asignados:", df_planograma["NUM_FRENTES"].sum())
    print("Charolas utilizadas:", df_planograma["CHAROLA"].nunique())

    return pd.DataFrame(resumen)


# ===================== VISUALIZACIÓN RECTÁNGULOS =====================
def color_producto(nombre, pesado=False):
    nombre = str(nombre).lower()

    if pesado:
        return "#444444"
    elif "coca" in nombre:
        return "#e41e3f"
    elif "pepsi" in nombre:
        return "#1f5fbf"
    elif "sprite" in nombre:
        return "#2ecc71"
    elif "fanta" in nombre:
        return "#f28c28"
    elif "fresca" in nombre:
        return "#66cdaa"
    elif "peñafiel" in nombre or "penafiel" in nombre:
        return "#3498db"
    elif "jugo" in nombre or "del valle" in nombre:
        return "#f39c12"
    elif "agua" in nombre:
        return "#5dade2"
    else:
        return "#7ac943"

from matplotlib.backends.backend_pdf import PdfPages
def visualizar_gondola_rectangulos(
    df_planograma,
    nombre_archivo="Resultados/planograma_gondola_premium.pdf"
):
    charolas = sorted(T_inicial.keys())

    # Agrupar las charolas en sus estantes correspondientes
    grupos_estantes = [
        charolas[i:i + CHAROLAS_POR_ESTANTE]
        for i in range(0, len(charolas), CHAROLAS_POR_ESTANTE)
    ]

    ancho_real_charola = max(T_inicial.values())
    escala_x = 55 / ancho_real_charola

    # ---- CONFIGURACIÓN DE GEOMETRÍA EXPANDIDA NO COMPRIMIDA ----
    alto_charola = 12.0        # Altura generosa para que la botella luzca esbelta
    espacio_charolas = 15.0    # Separación vertical amplia entre entrepaños

    # Abrimos el contenedor PDF multipágina de Matplotlib
    with PdfPages(nombre_archivo) as pdf:
        
        for num_estante, grupo in enumerate(grupos_estantes, start=1):
            # Creamos una figura independiente (A4 horizontal aproximado) por cada estante
            fig, ax = plt.subplots(figsize=(18, 12), facecolor='#fdfdfd')
            ax.set_facecolor('#fdfdfd')
            
            # El origen vertical se reinicia en cada página
            alto_estante = len(grupo) * espacio_charolas + 8
            y_actual = alto_estante

            # Encabezado elegante de la página actual
            ax.text(
                0,
                y_actual - 3,
                f"ESTANTE {num_estante}  •  Módulo de Charolas {min(grupo)} a {max(grupo)}",
                fontsize=16,
                fontweight="bold",
                color="#2c3e50",
                ha="left",
                va="center"
            )
            
            ax.text(
                0,
                y_actual - 5.5,
                f"Segmento: {SEGMENTO_OBJETIVO} | Mueble: {MUEBLE_OBJETIVO} | Categoría: {PLANOGRUPO_OBJETIVO}",
                fontsize=10,
                color="#7f8c8d",
                ha="left",
                va="center"
            )

            y_actual -= 6.0

            for charola in grupo:
                y_actual -= espacio_charolas

                capacidad = T_inicial[charola]
                capacidad_esc = capacidad * escala_x

                # Indicador de Charola a la izquierda
                ax.text(
                    -2.0,
                    y_actual + alto_charola / 2,
                    f"Charola {charola:02d}",
                    ha="right",
                    va="center",
                    fontsize=11,
                    color="#34495e",
                    fontweight="bold"
                )

                # Línea base de soporte físico del estante
                ax.plot(
                    [-0.5, capacidad_esc + 0.5],
                    [y_actual, y_actual],
                    color="#bdc3c7",
                    linewidth=3.5,
                    zorder=1
                )

                productos_charola = (
                    df_planograma[df_planograma["CHAROLA"] == charola]
                    .sort_values("UBICACION_BANDEJA")
                )

                x_actual = 0

                for _, row in productos_charola.iterrows():
                    nombre = row.get("ITEM_DESC", f"UPC {str(row['UPC_CVE'])[-4:]}")
                    frentes = int(row["NUM_FRENTES"])
                    ancho = float(row["ANCHO"])
                    pesado = bool(row.get("ES_PESADO", False))

                    if x_actual > 0:
                        x_actual += ESPACIO_ENTRE_PRODUCTOS * escala_x

                    ancho_total_producto = ancho * frentes * escala_x
                    ancho_frente = ancho_total_producto / max(frentes, 1)

                    # Estilizado vertical de botellas normales vs pesadas (grandes)
                    alto_bto = alto_charola * 0.95 if pesado else alto_charola * 0.75

                    # Proporciones anatómicas de la botella estilizada
                    alto_cuerpo = alto_bto * 0.62
                    alto_cuello = alto_bto * 0.22
                    alto_tapa = alto_bto * 0.08
                    alto_hombro = alto_bto * 0.08

                    base_color = color_producto(nombre, pesado=pesado)

                    for f in range(frentes):
                        x_frente_inicio = x_actual + f * ancho_frente
                        w_bto = ancho_frente * 0.88  # Separación justa entre botellas contiguas
                        x_bto = x_frente_inicio + (ancho_frente - w_bto) / 2

                        # --- DIBUJO VECTORIAL DE LA BOTELLA ---
                        
                        # 1. Cuerpo Principal
                        ax.add_patch(
                            patches.Rectangle(
                                (x_bto, y_actual),
                                w_bto,
                                alto_cuerpo,
                                linewidth=0, facecolor=base_color, alpha=0.9, zorder=2
                            )
                        )

                        # 2. Hombros (Trapecio de transición)
                        w_cuello = w_bto * 0.35
                        x_cuello = x_bto + (w_bto - w_cuello) / 2
                        y_hombro_inicio = y_actual + alto_cuerpo
                        y_hombro_fin = y_hombro_inicio + alto_hombro

                        puntos_hombro = [
                            [x_bto, y_hombro_inicio],
                            [x_cuello, y_hombro_fin],
                            [x_cuello + w_cuello, y_hombro_fin],
                            [x_bto + w_bto, y_hombro_inicio]
                        ]
                        ax.add_patch(
                            patches.Polygon(
                                puntos_hombro,
                                linewidth=0, facecolor=base_color, alpha=0.9, zorder=2
                            )
                        )

                        # 3. Cuello de la botella
                        ax.add_patch(
                            patches.Rectangle(
                                (x_cuello, y_hombro_fin),
                                w_cuello,
                                alto_cuello,
                                linewidth=0, facecolor=base_color, alpha=0.9, zorder=2
                            )
                        )

                        # 4. Tapa de Rosca
                        y_tapa = y_hombro_fin + alto_cuello
                        w_tapa = w_cuello * 1.12
                        x_tapa = x_cuello - (w_tapa - w_cuello) / 2
                        
                        ax.add_patch(
                            patches.Rectangle(
                                (x_tapa, y_tapa),
                                w_tapa,
                                alto_tapa,
                                linewidth=0, 
                                facecolor="#2c3e50" if base_color != "#34495e" else "#11161b", 
                                alpha=0.95, zorder=3
                            )
                        )

                        # 5. Reflejo Cilíndrico de Luz (Efecto volumen 3D Glass)
                        ax.add_patch(
                            patches.Rectangle(
                                (x_bto + w_bto * 0.08, y_actual + alto_bto * 0.03),
                                w_bto * 0.12,
                                alto_cuerpo * 0.94,
                                linewidth=0, facecolor="white", alpha=0.22, zorder=4
                            )
                        )

                        # --- TEXTO DE MARCA / PRODUCTO ---
                        # Al estar espaciado, el texto vertical queda perfectamente nítido y legible
                        if f == 0 or w_bto > 1.2:
                            texto_limpio = nombre.split()[0][:10]
                            ax.text(
                                x_bto + w_bto / 2,
                                y_actual + alto_cuerpo / 2,
                                texto_limpio,
                                ha="center",
                                va="center",
                                rotation=90,
                                fontsize=8,
                                color="white" if base_color != "#e67e22" else "#2c3e50",
                                fontweight="bold",
                                clip_on=True,
                                zorder=5
                            )

                    x_actual += ancho_total_producto

            # Límites óptimos por página/estante
            ax.set_xlim(-6, 60)
            ax.set_ylim(-2, alto_estante)
            ax.set_yticks([])
            ax.set_xlabel("Longitud de la Charola Ocupada (cm)", fontsize=11, color="#7f8c8d", labelpad=15)
            
            ax.grid(axis="x", linestyle=":", alpha=0.25, color="#bdc3c7")
            
            for spine in ["top", "left", "right", "bottom"]:
                ax.spines[spine].set_visible(False)

            plt.tight_layout()
            
            # Guardamos la página actual en el archivo PDF estructurado
            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)

    print(f"\n El Planograma vectorial en formato PDF ha sido generado exitosamente: {nombre_archivo}")
# ===================== CORRIDAS =====================
def correr_multiples_corridas(num_corridas=5):
    resultados_corridas = []
    ubicaciones = []

    for corrida in range(1, num_corridas + 1):
        print(f"\n========== CORRIDA {corrida}/{num_corridas} ==========")

        sol, gan = ejecutar_abc(
            num_abejas_empleadas=15,
            num_abejas_observadoras=15,
            ciclos=40,
            limite_abandono=10,
            num_simulaciones=50,
            seed=corrida,
            verbose=False
        )

        df_corrida = solucion_a_planograma(sol, gan)
        df_corrida["CORRIDA"] = corrida

        resultados_corridas.append({
            "CORRIDA": corrida,
            "GANANCIA_ESPERADA": gan,
            "PRODUCTOS_USADOS": df_corrida["UPC_CVE"].nunique(),
            "FRENTES": df_corrida["NUM_FRENTES"].sum(),
            "CHAROLAS_USADAS": df_corrida["CHAROLA"].nunique()
        })

        ubicaciones.append(
            df_corrida[
                [
                    "CORRIDA",
                    "UPC_CVE",
                    "ITEM_DESC",
                    "CHAROLA",
                    "UBICACION_BANDEJA",
                    "X_INICIO",
                    "X_FIN",
                    "Y"
                ]
            ]
        )

    df_resumen = pd.DataFrame(resultados_corridas)
    df_ubicaciones = pd.concat(ubicaciones, ignore_index=True)

    df_valor_esperado = (
        df_ubicaciones
        .groupby(["UPC_CVE", "ITEM_DESC"])
        .agg(
            E_CHAROLA=("CHAROLA", "mean"),
            E_UBICACION_BANDEJA=("UBICACION_BANDEJA", "mean"),
            E_X_INICIO=("X_INICIO", "mean"),
            E_X_FIN=("X_FIN", "mean"),
            E_Y=("Y", "mean"),
            DESV_CHAROLA=("CHAROLA", "std"),
            N_CORRIDAS=("CORRIDA", "nunique")
        )
        .reset_index()
    )

    frecuencias = (
        df_ubicaciones
        .groupby(["UPC_CVE", "ITEM_DESC", "CHAROLA"])
        .size()
        .reset_index(name="FRECUENCIA")
    )

    frecuencias["PROBABILIDAD"] = (
        frecuencias
        .groupby("UPC_CVE")["FRECUENCIA"]
        .transform(lambda x: x / x.sum())
    )

    idx = frecuencias.groupby("UPC_CVE")["PROBABILIDAD"].idxmax()

    df_charola_mas_probable = frecuencias.loc[idx].rename(
        columns={
            "CHAROLA": "CHAROLA_MAS_PROBABLE",
            "PROBABILIDAD": "PROB_CHAROLA_MAS_PROBABLE"
        }
    )

    df_valor_esperado = df_valor_esperado.merge(
        df_charola_mas_probable[
            [
                "UPC_CVE",
                "CHAROLA_MAS_PROBABLE",
                "PROB_CHAROLA_MAS_PROBABLE"
            ]
        ],
        on="UPC_CVE",
        how="left"
    )

    df_resumen.to_csv("Resultados/resumen_corridas.csv", index=False, encoding="utf-8-sig")
    df_ubicaciones.to_csv("Resultados/ubicaciones_corridas.csv", index=False, encoding="utf-8-sig")
    df_valor_esperado.to_csv("Resultados/valor_esperado_ubicacion.csv", index=False, encoding="utf-8-sig")

    return df_resumen, df_ubicaciones, df_valor_esperado


# ===================== SENSIBILIDAD =====================
def analisis_sensibilidad():
    escenarios = [
        {"ESCENARIO": "Base", "ABEJAS": 15, "OBS": 15, "CICLOS": 40, "SIM": 50},
        {"ESCENARIO": "Menos abejas", "ABEJAS": 10, "OBS": 10, "CICLOS": 40, "SIM": 50},
        {"ESCENARIO": "Más abejas", "ABEJAS": 25, "OBS": 25, "CICLOS": 40, "SIM": 50},
        {"ESCENARIO": "Menos simulaciones", "ABEJAS": 15, "OBS": 15, "CICLOS": 40, "SIM": 20},
        {"ESCENARIO": "Más simulaciones", "ABEJAS": 15, "OBS": 15, "CICLOS": 40, "SIM": 100},
    ]

    resultados = []

    for idx, esc in enumerate(escenarios, start=1):
        print(f"\nEscenario: {esc['ESCENARIO']}")

        sol, gan = ejecutar_abc(
            num_abejas_empleadas=esc["ABEJAS"],
            num_abejas_observadoras=esc["OBS"],
            ciclos=esc["CICLOS"],
            limite_abandono=10,
            num_simulaciones=esc["SIM"],
            seed=idx,
            verbose=False
        )

        df_tmp = solucion_a_planograma(sol, gan)

        resultados.append({
            "ESCENARIO": esc["ESCENARIO"],
            "ABEJAS_EMPLEADAS": esc["ABEJAS"],
            "ABEJAS_OBSERVADORAS": esc["OBS"],
            "CICLOS": esc["CICLOS"],
            "NUM_SIMULACIONES": esc["SIM"],
            "GANANCIA_ESPERADA": gan,
            "PRODUCTOS_USADOS": df_tmp["UPC_CVE"].nunique(),
            "FRENTES": df_tmp["NUM_FRENTES"].sum(),
            "CHAROLAS_USADAS": df_tmp["CHAROLA"].nunique()
        })

    df_sensibilidad = pd.DataFrame(resultados)
    df_sensibilidad.to_csv("Resultados/analisis_sensibilidad.csv", index=False, encoding="utf-8-sig")

    return df_sensibilidad


# ===================== EJECUCIÓN PRINCIPAL =====================
print(
    f"\nOptimizando Planograma para: "
    f"{SEGMENTO_OBJETIVO} - {MUEBLE_OBJETIVO} - {PLANOGRUPO_OBJETIVO}"
)

inicio_abc = time.perf_counter()

mejor_solucion, mejor_ganancia = ejecutar_abc(
    num_abejas_empleadas=15,
    num_abejas_observadoras=15,
    ciclos=40,
    limite_abandono=10,
    num_simulaciones=50,
    seed=123,
    verbose=True
)

fin_abc = time.perf_counter()

inicio_planograma = time.perf_counter()
df_planograma = solucion_a_planograma(mejor_solucion, mejor_ganancia)
fin_planograma = time.perf_counter()

df_planograma.to_csv("Resultados/planograma.csv", index=False, encoding="utf-8-sig")
df_planograma.to_csv("Bases de datos/planograma.csv", index=False, encoding="utf-8-sig")

inicio_validacion = time.perf_counter()
df_resumen_charolas = validar_planograma(df_planograma)
fin_validacion = time.perf_counter()

df_resumen_charolas.to_csv("Resultados/resumen_charolas.csv", index=False, encoding="utf-8-sig")

inicio_visualizacion = time.perf_counter()
visualizar_gondola_rectangulos(df_planograma)
fin_visualizacion = time.perf_counter()

print("\nGanancia esperada final:", round(mejor_ganancia, 2))

inicio_corridas = time.perf_counter()
df_resumen_corridas, df_ubicaciones, df_valor_esperado = correr_multiples_corridas(num_corridas=5)
fin_corridas = time.perf_counter()

inicio_sensibilidad = time.perf_counter()
df_sensibilidad = analisis_sensibilidad()
fin_sensibilidad = time.perf_counter()

fin_total = time.perf_counter()

df_tiempos = pd.DataFrame([
    {"PROCESO": "Optimización ABC", "TIEMPO_SEGUNDOS": round(fin_abc - inicio_abc, 4)},
    {"PROCESO": "Construcción del planograma", "TIEMPO_SEGUNDOS": round(fin_planograma - inicio_planograma, 4)},
    {"PROCESO": "Validación del planograma", "TIEMPO_SEGUNDOS": round(fin_validacion - inicio_validacion, 4)},
    {"PROCESO": "Visualización de góndola", "TIEMPO_SEGUNDOS": round(fin_visualizacion - inicio_visualizacion, 4)},
    {"PROCESO": "Cinco corridas", "TIEMPO_SEGUNDOS": round(fin_corridas - inicio_corridas, 4)},
    {"PROCESO": "Análisis de sensibilidad", "TIEMPO_SEGUNDOS": round(fin_sensibilidad - inicio_sensibilidad, 4)},
    {"PROCESO": "Tiempo total", "TIEMPO_SEGUNDOS": round(fin_total - inicio_total, 4)}
])

df_tiempos.to_csv("Resultados/tiempos_ejecucion.csv", index=False, encoding="utf-8-sig")

df_estructura_modelo = analizar_estructura_modelo()
print("\n================ ESTRUCTURA DEL MODELO DE OPTIMIZACIÓN ================")
print(df_estructura_modelo.to_string(index=False))
print("======================================================================")


print("\nTabla de tiempos:")
print(df_tiempos)

print("\nArchivos generados en carpeta Resultados.")