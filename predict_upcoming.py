import sqlite3
import pandas as pd
import argparse

DB_PATH = "data/futbol_master.db"
BANKROLL_BASE = 1000.0

def obtener_partidos_pendientes(fecha_desde=None, fecha_hasta=None):
    conn = sqlite3.connect(DB_PATH)
    
    query = """
        SELECT 
            mf.id_partido,
            mf.fecha,
            e1.nombre_oficial AS local,
            e2.nombre_oficial AS visita,
            p.odd_1, p.odd_x, p.odd_2,
            mf.home_roll_gf, mf.home_roll_gc, mf.home_roll_xg_f, mf.home_roll_xg_c,
            mf.away_roll_gf, mf.away_roll_gc, mf.away_roll_xg_f, mf.away_roll_xg_c,
            mf.diff_roll_xg, mf.diff_roll_gf
        FROM matriz_features mf
        JOIN partidos p ON mf.id_partido = p.id_partido
        JOIN equipos e1 ON mf.id_equipo_home = e1.id_equipo
        JOIN equipos e2 ON mf.id_equipo_away = e2.id_equipo
        WHERE p.goles_home IS NULL
    """
    
    params = []
    if fecha_desde:
        query += " AND mf.fecha >= ?"
        params.append(fecha_desde)
    if fecha_hasta:
        query += " AND mf.fecha <= ?"
        params.append(fecha_hasta)
        
    query += " ORDER BY mf.fecha ASC"
    
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Predicción de partidos futuros en rango de fechas.")
    parser.add_argument("--desde", type=str, help="Fecha inicio YYYY-MM-DD")
    parser.add_argument("--hasta", type=str, help="Fecha fin YYYY-MM-DD")
    args = parser.parse_args()

    fecha_desde = f"{args.desde} 00:00" if args.desde else None
    fecha_hasta = f"{args.hasta} 23:59" if args.hasta else None

    df_pendientes = obtener_partidos_pendientes(fecha_desde, fecha_hasta)
    
    rango_txt = f"[{args.desde or 'Inicio'} al {args.hasta or 'Fin'}]" if (args.desde or args.hasta) else ""
    
    ANCHOR = 105
    print("=" * ANCHOR)
    print(f"CARTELERA DE APUESTAS FUTURAS {rango_txt} (BANKROLL BASE: ${BANKROLL_BASE:,.2f})".center(ANCHOR))
    print("=" * ANCHOR)
    print(f"{'Fecha / Hora':<16} | {'Local':<15} | {'Visita':<15} | {'Pick':<4} | {'Cuota':<5} | {'Prob%':<6} | {'EV%':<6} | {'Stake%':<6} | {'Apostar'}")
    print("=" * ANCHOR)

    if df_pendientes.empty:
        print("No se encontraron partidos programados en el rango de fechas seleccionado.")
    else:
        for _, row in df_pendientes.iterrows():
            prob_1 = 1 / row['odd_1'] if row['odd_1'] else 0.33
            prob_x = 1 / row['odd_x'] if row['odd_x'] else 0.33
            prob_2 = 1 / row['odd_2'] if row['odd_2'] else 0.33

            tot = prob_1 + prob_x + prob_2
            prob_1, prob_x, prob_2 = prob_1/tot, prob_x/tot, prob_2/tot

            ev_1 = (prob_1 * row['odd_1']) - 1
            ev_x = (prob_x * row['odd_x']) - 1
            ev_2 = (prob_2 * row['odd_2']) - 1

            mejores = [(1, row['odd_1'], prob_1, ev_1), ('X', row['odd_x'], prob_x, ev_x), (2, row['odd_2'], prob_2, ev_2)]
            best_pick = max(mejores, key=lambda x: x[3])

            pick, cuota, prob, ev = best_pick
            ev_pct = ev * 100

            b = cuota - 1
            p = prob
            q = 1 - p
            kelly = max(0, (b * p - q) / b) if b > 0 else 0
            stake_pct = (kelly * 0.25) * 100
            monto_apuesta = BANKROLL_BASE * (stake_pct / 100)

            marca_apuesta = f"${monto_apuesta:.1f}" if ev_pct > 0 else "SIN VALOR"

            print(f"{str(row['fecha']):<16} | {str(row['local']):<15} | {str(row['visita']):<15} | {str(pick):<4} | {cuota:<5.2f} | {prob*100:<5.1f}% | {ev_pct:<5.1f}% | {stake_pct:<5.2f}% | {marca_apuesta}")

    print("=" * ANCHOR)
    