import io
import re
from urllib.parse import quote
import pandas as pd
import streamlit as st
import os

# Módulos para generación de PDF
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

# 1. Configuración de la página
st.set_page_config(
    page_title="Visualizador de Horarios - IAPCH",
    page_icon="📚",
    layout="wide"
)

# 2. Estilos personalizados CSS
st.markdown("""
    <style>
    div[data-testid="stMetricValue"] {
        color: #1b365d;
        font-weight: bold;
    }
    section[data-testid="stSidebar"] {
        background-color: #f8f9fa;
        border-right: 1px solid #e9ecef;
    }
    .stMultiSelect div[data-baseweb="select"] {
        border-radius: 8px;
    }
    </style>
""", unsafe_allow_html=True)

# 3. Membrete e Imagen Institucional
with st.container():
    st.markdown("""
        <div style="background: linear-gradient(135deg, #1b365d 0%, #2b548a 100%); padding: 20px; border-radius: 12px; margin-bottom: 25px; box-shadow: 0 4px 10px rgba(0,0,0,0.15); text-align: center;">
    """, unsafe_allow_html=True)
    
    st.image("Membrete-UNVMHumanas.png", width=350)
    
    st.markdown("""
            <h1 style="color: white !important; font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; font-weight: 700; margin-top: 10px; margin-bottom: 5px; font-size: 2rem;">Visualizador Unificado de Horarios</h1>
        </div>
    """, unsafe_allow_html=True)

# 4. Carga de datos con caché
@st.cache_data(ttl=600)
def cargar_datos():
    sheet_id = "1Zn7SP9IEHU0Sv7m85rNskvq2YfH7iFbPwgG0Tw0IVUc"
    
    hoja_1c = quote("1° Cuatrimestre")
    hoja_2c = quote("2° Cuatrimestre")
    
    url_1c = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet={hoja_1c}"
    url_2c = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet={hoja_2c}"
    
    df1 = pd.read_csv(url_1c)
    df2 = pd.read_csv(url_2c)
    
    df1["Cuatrimestre"] = "1° Cuatrimestre"
    df2["Cuatrimestre"] = "2° Cuatrimestre"
    
    df = pd.concat([df1, df2], ignore_index=True)
    columnas = ["Cuatrimestre", "Carrera", "Año / Pestaña", "Hora", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes"]
    df = df[columnas].fillna("")

    # Normalizar la columna "Año / Pestaña" (e.g. "1 año", "1er Año", "1° Año", "1º AÑO" -> "1° Año")
    def normalizar_anio(val):
        val_str = str(val).strip()
        if not val_str:
            return ""
        
        match = re.search(r'(\d+)', val_str)
        if match:
            num = match.group(1)
            return f"{num}° Año"
        return val_str

    df["Año / Pestaña"] = df["Año / Pestaña"].apply(normalizar_anio)

    # Normalizar formatos de hora como "21 a 22" -> "21:00 a 22:00"
    def normalizar_hora(hora_str):
        if not str(hora_str).strip():
            return ""
        partes = str(hora_str).split(" a ")
        if len(partes) == 2:
            h_inicio = partes[0].strip()
            h_fin = partes[1].strip()
            if ":" not in h_inicio:
                h_inicio = f"{int(h_inicio):02d}:00" if h_inicio.isdigit() else h_inicio
            if ":" not in h_fin:
                h_fin = f"{int(h_fin):02d}:00" if h_fin.isdigit() else h_fin
            return f"{h_inicio} a {h_fin}"
        return str(hora_str)

    df["Hora"] = df["Hora"].apply(normalizar_hora)
    return df

# Asignación global de los datos cargados
df = cargar_datos()

def agregar_membrete(canvas, doc):
    canvas.saveState()
    ruta_imagen = "Membrete-UNVMHumanas.png"
    if os.path.exists(ruta_imagen):
        ancho_pagina, alto_pagina = doc.pagesize
        # Posición en el extremo superior izquierdo
        x = 15
        y = alto_pagina - 55  # Ubicación según la altura de la página
        ancho_imagen = 140
        alto_imagen = 45
        
        canvas.drawImage(
            ruta_imagen, 
            x=x, 
            y=y, 
            width=ancho_imagen, 
            height=alto_imagen, 
            preserveAspectRatio=True, 
            mask='auto'
        )
    canvas.restoreState()

def generar_pdf(df_exportar):
    buffer = io.BytesIO()
    # Hoja A4 en orientación horizontal (landscape) con margen superior aumentado para el membrete
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=15,
        leftMargin=15,
        topMargin=55,
        bottomMargin=20
    )
    elements = []

    styles = getSampleStyleSheet()
    title_style = styles['Heading2']
    title_style.textColor = colors.HexColor("#1b365d")
    
    elements.append(Paragraph("<b>Visualizador de Horarios - IAPCH</b>", title_style))
    elements.append(Spacer(1, 10))

    # Estilos de celda con ajuste automático de texto (Word Wrap)
    style_header = styles['Normal'].clone('HeaderStyle')
    style_header.fontName = 'Helvetica-Bold'
    style_header.fontSize = 8
    style_header.textColor = colors.whitesmoke
    style_header.alignment = 1  # Centrado

    style_cell = styles['Normal'].clone('CellStyle')
    style_cell.fontName = 'Helvetica'
    style_cell.fontSize = 7
    style_cell.leading = 9     # Interlineado para textos de múltiples líneas
    style_cell.alignment = 1   # Centrado

    # Convertir encabezados y contenido a objetos Paragraph para permitir salto de línea
    datos_header = [Paragraph(str(col), style_header) for col in df_exportar.columns]
    
    datos_filas = []
    for fila in df_exportar.astype(str).values:
        datos_filas.append([Paragraph(cell, style_cell) for cell in fila])

    datos = [datos_header] + datos_filas

    # Calcular ancho total disponible en A4 landscape (~790 puntos)
    num_cols = len(df_exportar.columns)
    ancho_disponible = 790
    ancho_columna = ancho_disponible / num_cols if num_cols > 0 else 100
    col_widths = [ancho_columna] * num_cols

    # Creación y estilo de la tabla PDF
    tabla = Table(datos, colWidths=col_widths, repeatRows=1)
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1b365d')),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 5),
        ('TOPPADDING', (0, 0), (-1, 0), 5),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8f9fa')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e9ecef')),
    ]))

    elements.append(tabla)
    
    # Renderizado agregando el membrete a todas las páginas
    doc.build(
        elements,
        onFirstPage=agregar_membrete,
        onLaterPages=agregar_membrete
    )
    
    buffer.seek(0)
    return buffer

# 5. Filtros en la barra lateral
st.sidebar.markdown("### 🔍 Filtros de Búsqueda")

# 1. Filtro Cuatrimestre
cuatrimestres = st.sidebar.multiselect(
    "🗓️ Cuatrimestre", 
    options=df["Cuatrimestre"].unique(), 
    default=df["Cuatrimestre"].unique()
)

# 2. Filtro Carrera
df_cuat = df[df["Cuatrimestre"].isin(cuatrimestres)]
carreras_disponibles = sorted([c for c in df_cuat["Carrera"].unique() if str(c).strip() != ""])
carreras = st.sidebar.multiselect("🎓 Carrera", options=carreras_disponibles, default=[])

# 3. Filtro Año
df_carrera = df_cuat[df_cuat["Carrera"].isin(carreras)] if carreras else df_cuat
anios_disponibles = sorted([a for a in df_carrera["Año / Pestaña"].unique() if str(a).strip() != ""])
anios = st.sidebar.multiselect("📌 Año / Pestaña", options=anios_disponibles, default=[])

# 4. Filtro Día de la Semana
dias_semana = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes"]
dias_seleccionados = st.sidebar.multiselect("📅 Día de la Semana", options=dias_semana, default=[])

# 5. Filtro por Rango de Horario
horarios_disponibles = sorted([h for h in df_carrera["Hora"].unique() if str(h).strip() != ""])
horarios = st.sidebar.multiselect("⏰ Rango Horario", options=horarios_disponibles, default=[])

# 6. Buscador libre
busqueda = st.sidebar.text_input("🔎 Buscar Materia, Profesor o Aula")

st.sidebar.markdown("---")
st.sidebar.caption("💡 *Tip: Selecciona un día para ver solo las materias dictadas en esa jornada.*")

# 6. Filtrado de datos
df_final = df_cuat.copy()

if carreras:
    df_final = df_final[df_final["Carrera"].isin(carreras)]

if anios:
    df_final = df_final[df_final["Año / Pestaña"].isin(anios)]

if horarios:
    df_final = df_final[df_final["Hora"].isin(horarios)]

# Filtrado por Días seleccionados y selección dinámica de columnas
if dias_seleccionados:
    mask_dias = df_final[dias_seleccionados].apply(lambda row: row.astype(str).str.strip().ne("").any(), axis=1)
    df_final = df_final[mask_dias]
    columnas_a_mostrar = ["Cuatrimestre", "Carrera", "Año / Pestaña", "Hora"] + dias_seleccionados
    df_final = df_final[columnas_a_mostrar]

if busqueda:
    mask = df_final.apply(lambda row: row.astype(str).str.contains(busqueda, case=False).any(), axis=1)
    df_final = df_final[mask]

# 7. Renderizado de resultados
col1, col2 = st.columns([1, 1])
with col1:
    st.metric("Clases encontradas", len(df_final))

if not df_final.empty:
    with col2:
        pdf_bytes = generar_pdf(df_final)
        st.download_button(
            label="📄 Descargar Tabla Filtrada (PDF)",
            data=pdf_bytes,
            file_name="horarios_filtrados.pdf",
            mime="application/pdf",
            use_container_width=True
        )

    config_columnas = {
        "Cuatrimestre": st.column_config.TextColumn("Cuatrimestre", width="small"),
        "Carrera": st.column_config.TextColumn("Carrera", width="small"),
        "Año / Pestaña": st.column_config.TextColumn("Año / Pestaña", width="small"),
        "Hora": st.column_config.TextColumn("Hora", width="small")
    }
    
    for dia in ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes"]:
        if dia in df_final.columns:
            config_columnas[dia] = st.column_config.TextColumn(dia, width="medium")

    st.dataframe(
        df_final,
        use_container_width=True,
        hide_index=True,
        height=550,
        column_config=config_columnas
    )
else:
    st.warning("No se encontraron resultados para los filtros seleccionados.")