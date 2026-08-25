import streamlit as st
import pandas as pd
import sqlite3
import subprocess

# Configuración de página
st.set_page_config(page_title="Panel de Predicciones y Apuestas de Valor", page_icon="⚽", layout="wide")

st.title("⚽ Panel de Predicciones y Apuestas de Valor")
st.write("Selecciona el rango de fechas, la liga e ingresa la programación masiva con sus cuotas reales.")

# 1. Filtros Principales (Liga, Temporada y Rango de Fechas)
col_liga, col_temp, col_desde, col_hasta = st.columns([2, 1, 1.5, 1.5])

with col_liga:
    liga_seleccionada = st.selectbox(
        "Selecciona la Liga:",
        options=["ENG1", "ESP1", "CHI1", "ITA1", "GER1"],
        format_func=lambda x: {
            "ENG1": "ENG1 - Premier League (Inglaterra)",
            "ESP1": "ESP1 - LaLiga (España)",
            "CHI1": "CHI1 - Primera División (Chile)",
            "ITA1": "ITA1 - Serie A (Italia)",
            "GER1": "GER1 - Bundesliga (Alemania)"
        }.get(x, x)
    )

with col_temp:
    temporada = st.text_input("Temporada:", value="2026")

with col_desde:
    fecha_desde = st.date_input("DESDE:")

with col_hasta:
    fecha_hasta = st.date_input("HASTA:")

# 2. Plantillas de Ejemplo según la Liga Seleccionada
plantillas_ejemplo = {
    "CHI1": pd.DataFrame({
        "Fecha y Hora (YYYY-MM-DD HH:MM)": ["2026-08-28 18:00", "2026-08-29 15:00"],
        "Equipo Local": ["U. de Chile", "U. Catolica"],
        "Equipo Visita": ["Colo-Colo", "Everton"],
        "Cuota (1)": [2.45, 2.10],
        "Cuota (X)": [3.10, 3.25],
        "Cuota (2)": [2.90, 3.40]
    }),
    "ENG1": pd.DataFrame({
        "Fecha y Hora (YYYY-MM-DD HH:MM)": ["2026-08-22 10:00", "2026-08-31 15:00"],
        "Equipo Local": ["Ipswich", "Aston Villa"],
        "Equipo Visita": ["Sunderland", "Arsenal"],
        "Cuota (1)": [2.78, 3.10],
        "Cuota (X)": [3.28, 4.10],
        "Cuota (2)": [2.73, 2.40]
    })
}

# Cargar plantilla predeterminada o tabla vacía
df_base = plantillas_ejemplo.get(
    liga_seleccionada, 
    pd.DataFrame({
        "Fecha y Hora (YYYY-MM-DD HH:MM)": [f"{fecha_desde} 15:00"],
        "Equipo Local": [""],
        "Equipo Visita": [""],
        "Cuota (1)": [1.01],
        "Cuota (X)": [1.01],
        "Cuota (2)": [1.01]
    })
)

st.markdown("---")
st.subheader(f"📋 Ingesta Masiva de Partidos — {liga_seleccionada}")

# Editor de datos interactivo
partidos_editables = st.data_editor(
    df_base,
    num_rows="dynamic",
    use_container_width=True,
    key=f"editor_{liga_seleccionada}", # Key dinámica para limpiar al cambiar de liga
    column_config={
        "Fecha y Hora (YYYY-MM-DD HH:MM)": st.column_config.TextColumn("Fecha y Hora", required=True),
        "Equipo Local": st.column_config.TextColumn("Local", required=True),
        "Equipo Visita": st.column_config.TextColumn("Visita", required=True),
        "Cuota (1)": st.column_config.NumberColumn("Cuota (1)", min_value=1.01, format="%.2f", required=True),
        "Cuota (X)": st.column_config.NumberColumn("Cuota (X)", min_value=1.01, format="%.2f", required=True),
        "Cuota (2)": st.column_config.NumberColumn("Cuota (2)", min_value=1.01, format="%.2f", required=True),
    }
)

st.markdown("---")

# 3. Botón para Procesar e Ingestar Todos los Partidos
if st.button("🚀 Analizar Rango de Partidos", use_container_width=True):
    with st.spinner("Ingestando programación en la base de datos..."):
        try:
            from ingestar_partidos_validados import insertar_partido_validado
            
            # Limpieza de partidos futuros dentro del rango seleccionado para la liga actual
            conn = sqlite3.connect("data/futbol_master.db")
            conn.execute(f"DELETE FROM partidos WHERE id_liga = '{liga_seleccionada}' AND goles_home IS NULL")
            conn.execute(f"DELETE FROM matriz_features WHERE id_liga = '{liga_seleccionada}' AND goles_home IS NULL")
            conn.commit()
            conn.close()

            # Procesar filas cargadas
            filas_procesadas = 0
            for _, fila in partidos_editables.iterrows():
                local = str(fila["Equipo Local"]).strip()
                visita = str(fila["Equipo Visita"]).strip()
                
                # Omitir filas vacías
                if local and visita:
                    insertar_partido_validado(
                        liga_seleccionada,
                        temporada,
                        str(fila["Fecha y Hora (YYYY-MM-DD HH:MM)"]),
                        local,
                        visita,
                        float(fila["Cuota (1)"]),
                        float(fila["Cuota (X)"]),
                        float(fila["Cuota (2)"])
                    )
                    filas_procesadas += 1

            st.success(f"¡{filas_procesadas} partidos de la liga {liga_seleccionada} fueron registrados!")
        except Exception as e:
            st.error(f"Error al registrar la programación: {e}")

    # 4. Ejecutar el Modelo Predictivo
    with st.spinner("Calculando probabilidades masivas y métricas de EV%..."):
        try:
            result = subprocess.run(
                ["python", "predict_upcoming.py"], 
                capture_output=True, 
                text=True, 
                check=True
            )
            st.markdown("### 📊 Resultado del Análisis y Cartelera de Apuestas")
            st.code(result.stdout, language="bash")
        except subprocess.CalledProcessError as e:
            st.error("Error al ejecutar el script predictivo:")
            st.code(e.stderr, language="bash")
            