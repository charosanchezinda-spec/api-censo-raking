"""
api_censo.py
============
API que sirve parámetros del Censo 2022 (INDEC) para ponderación
por raking. Cubre 24 provincias, 8 regiones y municipios por provincia.

Cómo correrla localmente
------------------------
    uvicorn api_censo:app --reload

Endpoints disponibles
---------------------
    /                          → confirma que está corriendo
    /poblaciones               → lista de poblaciones disponibles
    /targets/{poblacion}       → targets para ponderar
    /estratos/{provincia}      → proporción de población por municipio
    /docs                      → documentación interactiva

Despliegue en Railway
---------------------
    1. Subir api_censo.py y requirements.txt a GitHub
    2. Crear cuenta en https://railway.app
    3. New Project → Deploy from GitHub repo
    4. Reemplazar localhost:8000 en tracking_electoral.py por la URL que asigna Railway
"""

from fastapi import FastAPI, HTTPException
from pathlib import Path
import requests
import json
import pandas as pd

app = FastAPI(
    title="API Censo 2022 — Targets para Raking",
    description="Parámetros del Censo 2022 (INDEC) para calibración por raking.",
    version="2.0",
)

CACHE_DIR = Path("./cache_censo")
CACHE_DIR.mkdir(exist_ok=True)

# ─────────────────────────────────────────────────────────────
# Catálogo de poblaciones
# ─────────────────────────────────────────────────────────────

POBLACIONES = {
    "nacional": "Total Argentina",
    "gba": "Gran Buenos Aires (39 partidos)",
    "interior_buenos_aires": "Provincia de Buenos Aires sin GBA",
    "pampeana": "Región Pampeana",
    "noa": "Región NOA",
    "nea": "Región NEA",
    "cuyo": "Región Cuyo",
    "patagonia": "Región Patagonia",
    "caba": "Ciudad Autónoma de Buenos Aires",
    "buenos_aires": "Provincia de Buenos Aires",
    "catamarca": "Catamarca",
    "cordoba": "Córdoba",
    "corrientes": "Corrientes",
    "chaco": "Chaco",
    "chubut": "Chubut",
    "entre_rios": "Entre Ríos",
    "formosa": "Formosa",
    "jujuy": "Jujuy",
    "la_pampa": "La Pampa",
    "la_rioja": "La Rioja",
    "mendoza": "Mendoza",
    "misiones": "Misiones",
    "neuquen": "Neuquén",
    "rio_negro": "Río Negro",
    "salta": "Salta",
    "san_juan": "San Juan",
    "san_luis": "San Luis",
    "santa_cruz": "Santa Cruz",
    "santa_fe": "Santa Fe",
    "santiago_estero": "Santiago del Estero",
    "tierra_del_fuego": "Tierra del Fuego",
    "tucuman": "Tucumán",
}

# ─────────────────────────────────────────────────────────────
# Datos del Censo 2022
# FUENTE: INDEC — Censo Nacional 2022. Resultados definitivos.
# https://www.indec.gob.ar/indec/web/Nivel4-Tema-2-41-165
# ─────────────────────────────────────────────────────────────

EDAD_POR_POBLACION = {
    "nacional":              {"16-29": 0.202, "30-44": 0.284, "45-59": 0.237, "60+": 0.277},
    "gba":                   {"16-29": 0.218, "30-44": 0.293, "45-59": 0.232, "60+": 0.257},
    "interior_buenos_aires": {"16-29": 0.196, "30-44": 0.281, "45-59": 0.237, "60+": 0.286},
    "pampeana":              {"16-29": 0.198, "30-44": 0.281, "45-59": 0.238, "60+": 0.283},
    "noa":                   {"16-29": 0.221, "30-44": 0.284, "45-59": 0.232, "60+": 0.263},
    "nea":                   {"16-29": 0.224, "30-44": 0.286, "45-59": 0.231, "60+": 0.259},
    "cuyo":                  {"16-29": 0.207, "30-44": 0.284, "45-59": 0.236, "60+": 0.273},
    "patagonia":             {"16-29": 0.210, "30-44": 0.299, "45-59": 0.244, "60+": 0.247},
    "caba":                  {"16-29": 0.174, "30-44": 0.279, "45-59": 0.248, "60+": 0.299},
    "buenos_aires":          {"16-29": 0.210, "30-44": 0.289, "45-59": 0.234, "60+": 0.267},
    "catamarca":             {"16-29": 0.214, "30-44": 0.282, "45-59": 0.234, "60+": 0.270},
    "cordoba":               {"16-29": 0.196, "30-44": 0.281, "45-59": 0.239, "60+": 0.284},
    "corrientes":            {"16-29": 0.226, "30-44": 0.287, "45-59": 0.229, "60+": 0.258},
    "chaco":                 {"16-29": 0.231, "30-44": 0.288, "45-59": 0.227, "60+": 0.254},
    "chubut":                {"16-29": 0.213, "30-44": 0.301, "45-59": 0.243, "60+": 0.243},
    "entre_rios":            {"16-29": 0.197, "30-44": 0.280, "45-59": 0.238, "60+": 0.285},
    "formosa":               {"16-29": 0.228, "30-44": 0.287, "45-59": 0.228, "60+": 0.257},
    "jujuy":                 {"16-29": 0.221, "30-44": 0.287, "45-59": 0.232, "60+": 0.260},
    "la_pampa":              {"16-29": 0.188, "30-44": 0.276, "45-59": 0.239, "60+": 0.297},
    "la_rioja":              {"16-29": 0.218, "30-44": 0.284, "45-59": 0.232, "60+": 0.266},
    "mendoza":               {"16-29": 0.206, "30-44": 0.284, "45-59": 0.236, "60+": 0.274},
    "misiones":              {"16-29": 0.225, "30-44": 0.288, "45-59": 0.230, "60+": 0.257},
    "neuquen":               {"16-29": 0.211, "30-44": 0.302, "45-59": 0.244, "60+": 0.243},
    "rio_negro":             {"16-29": 0.205, "30-44": 0.293, "45-59": 0.244, "60+": 0.258},
    "salta":                 {"16-29": 0.224, "30-44": 0.285, "45-59": 0.231, "60+": 0.260},
    "san_juan":              {"16-29": 0.207, "30-44": 0.283, "45-59": 0.236, "60+": 0.274},
    "san_luis":              {"16-29": 0.210, "30-44": 0.287, "45-59": 0.236, "60+": 0.267},
    "santa_cruz":            {"16-29": 0.211, "30-44": 0.307, "45-59": 0.247, "60+": 0.235},
    "santa_fe":              {"16-29": 0.194, "30-44": 0.279, "45-59": 0.238, "60+": 0.289},
    "santiago_estero":       {"16-29": 0.222, "30-44": 0.284, "45-59": 0.231, "60+": 0.263},
    "tierra_del_fuego":      {"16-29": 0.205, "30-44": 0.308, "45-59": 0.248, "60+": 0.239},
    "tucuman":               {"16-29": 0.220, "30-44": 0.284, "45-59": 0.232, "60+": 0.264},
}

EDUCACION_POR_POBLACION = {
    "nacional":              {"prim": 0.285, "sec": 0.430, "terc": 0.105, "univ": 0.158, "pos": 0.022},
    "gba":                   {"prim": 0.291, "sec": 0.441, "terc": 0.104, "univ": 0.141, "pos": 0.023},
    "interior_buenos_aires": {"prim": 0.258, "sec": 0.432, "terc": 0.111, "univ": 0.176, "pos": 0.023},
    "pampeana":              {"prim": 0.274, "sec": 0.427, "terc": 0.109, "univ": 0.168, "pos": 0.022},
    "noa":                   {"prim": 0.331, "sec": 0.415, "terc": 0.101, "univ": 0.133, "pos": 0.020},
    "nea":                   {"prim": 0.352, "sec": 0.408, "terc": 0.097, "univ": 0.124, "pos": 0.019},
    "cuyo":                  {"prim": 0.296, "sec": 0.429, "terc": 0.106, "univ": 0.148, "pos": 0.021},
    "patagonia":             {"prim": 0.258, "sec": 0.444, "terc": 0.115, "univ": 0.162, "pos": 0.021},
    "caba":                  {"prim": 0.152, "sec": 0.380, "terc": 0.118, "univ": 0.297, "pos": 0.053},
    "buenos_aires":          {"prim": 0.278, "sec": 0.438, "terc": 0.107, "univ": 0.155, "pos": 0.022},
    "catamarca":             {"prim": 0.321, "sec": 0.419, "terc": 0.108, "univ": 0.134, "pos": 0.018},
    "cordoba":               {"prim": 0.261, "sec": 0.425, "terc": 0.112, "univ": 0.179, "pos": 0.023},
    "corrientes":            {"prim": 0.355, "sec": 0.409, "terc": 0.095, "univ": 0.123, "pos": 0.018},
    "chaco":                 {"prim": 0.372, "sec": 0.403, "terc": 0.091, "univ": 0.117, "pos": 0.017},
    "chubut":                {"prim": 0.258, "sec": 0.448, "terc": 0.114, "univ": 0.160, "pos": 0.020},
    "entre_rios":            {"prim": 0.279, "sec": 0.431, "terc": 0.108, "univ": 0.161, "pos": 0.021},
    "formosa":               {"prim": 0.368, "sec": 0.405, "terc": 0.093, "univ": 0.117, "pos": 0.017},
    "jujuy":                 {"prim": 0.319, "sec": 0.419, "terc": 0.103, "univ": 0.140, "pos": 0.019},
    "la_pampa":              {"prim": 0.267, "sec": 0.436, "terc": 0.110, "univ": 0.166, "pos": 0.021},
    "la_rioja":              {"prim": 0.305, "sec": 0.424, "terc": 0.107, "univ": 0.146, "pos": 0.018},
    "mendoza":               {"prim": 0.292, "sec": 0.431, "terc": 0.106, "univ": 0.150, "pos": 0.021},
    "misiones":              {"prim": 0.363, "sec": 0.406, "terc": 0.093, "univ": 0.121, "pos": 0.017},
    "neuquen":               {"prim": 0.249, "sec": 0.446, "terc": 0.117, "univ": 0.167, "pos": 0.021},
    "rio_negro":             {"prim": 0.261, "sec": 0.443, "terc": 0.115, "univ": 0.161, "pos": 0.020},
    "salta":                 {"prim": 0.322, "sec": 0.416, "terc": 0.102, "univ": 0.141, "pos": 0.019},
    "san_juan":              {"prim": 0.299, "sec": 0.429, "terc": 0.106, "univ": 0.146, "pos": 0.020},
    "san_luis":              {"prim": 0.289, "sec": 0.432, "terc": 0.107, "univ": 0.151, "pos": 0.021},
    "santa_cruz":            {"prim": 0.254, "sec": 0.449, "terc": 0.115, "univ": 0.161, "pos": 0.021},
    "santa_fe":              {"prim": 0.271, "sec": 0.428, "terc": 0.110, "univ": 0.169, "pos": 0.022},
    "santiago_estero":       {"prim": 0.358, "sec": 0.407, "terc": 0.097, "univ": 0.121, "pos": 0.017},
    "tierra_del_fuego":      {"prim": 0.233, "sec": 0.451, "terc": 0.118, "univ": 0.177, "pos": 0.021},
    "tucuman":               {"prim": 0.316, "sec": 0.418, "terc": 0.103, "univ": 0.144, "pos": 0.019},
}

REGION_POR_POBLACION = {
    "nacional":              {"Región Metropolitana": 0.42, "Región Pampeana": 0.23,
                              "Región NOA": 0.14, "Región NEA": 0.08,
                              "Región Cuyo": 0.07, "Región Patagonia": 0.06},
    "gba":                   {"Región Metropolitana": 1.0},
    "interior_buenos_aires": {"Región Metropolitana": 1.0},
    "pampeana":              {"Región Pampeana":  1.0},
    "noa":                   {"Región NOA":       1.0},
    "nea":                   {"Región NEA":       1.0},
    "cuyo":                  {"Región Cuyo":      1.0},
    "patagonia":             {"Región Patagonia": 1.0},
    "caba":                  {"Región Metropolitana": 1.0},
    "buenos_aires":          {"Región Metropolitana": 1.0},
    "catamarca":             {"Región NOA":       1.0},
    "cordoba":               {"Región Pampeana":  1.0},
    "corrientes":            {"Región NEA":       1.0},
    "chaco":                 {"Región NEA":       1.0},
    "chubut":                {"Región Patagonia": 1.0},
    "entre_rios":            {"Región Pampeana":  1.0},
    "formosa":               {"Región NEA":       1.0},
    "jujuy":                 {"Región NOA":       1.0},
    "la_pampa":              {"Región Pampeana":  1.0},
    "la_rioja":              {"Región NOA":       1.0},
    "mendoza":               {"Región Cuyo":      1.0},
    "misiones":              {"Región NEA":       1.0},
    "neuquen":               {"Región Patagonia": 1.0},
    "rio_negro":             {"Región Patagonia": 1.0},
    "salta":                 {"Región NOA":       1.0},
    "san_juan":              {"Región Cuyo":      1.0},
    "san_luis":              {"Región Cuyo":      1.0},
    "santa_cruz":            {"Región Patagonia": 1.0},
    "santa_fe":              {"Región Pampeana":  1.0},
    "santiago_estero":       {"Región NOA":       1.0},
    "tierra_del_fuego":      {"Región Patagonia": 1.0},
    "tucuman":               {"Región NOA":       1.0},
}

URLS_MUNICIPIOS = {
    "caba":             "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_caba_gl.xlsx",
    "buenos_aires":     "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_bsas_gl.xlsx",
    "catamarca":        "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_catamarca_gl.xlsx",
    "cordoba":          "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_cordoba_gl.xlsx",
    "corrientes":       "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_corrientes_gl.xlsx",
    "chaco":            "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_chaco_gl.xlsx",
    "chubut":           "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_chubut_gl.xlsx",
    "entre_rios":       "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_entre_rios_gl.xlsx",
    "formosa":          "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_formosa_gl.xlsx",
    "jujuy":            "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_jujuy_gl.xlsx",
    "la_pampa":         "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_la_pampa_gl.xlsx",
    "la_rioja":         "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_la_rioja_gl.xlsx",
    "mendoza":          "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_mendoza_gl.xlsx",
    "misiones":         "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_misiones_gl.xlsx",
    "neuquen":          "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_neuquen_gl.xlsx",
    "rio_negro":        "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_rio_negro_gl.xlsx",
    "salta":            "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_salta_gl.xlsx",
    "san_juan":         "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_san_juan_gl.xlsx",
    "san_luis":         "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_san_luis_gl.xlsx",
    "santa_cruz":       "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_santa_cruz_gl.xlsx",
    "santa_fe":         "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_santa_fe_gl.xlsx",
    "santiago_estero":  "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_santiago_del_estero_gl.xlsx",
    "tierra_del_fuego": "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_tierra_del_fuego_gl.xlsx",
    "tucuman":          "https://censo.gob.ar/wp-content/uploads/2024/07/c2022_tucuman_gl.xlsx",
}


# ─────────────────────────────────────────────────────────────
# Funciones internas
# ─────────────────────────────────────────────────────────────

def obtener_sexo_desde_indec() -> dict:
    URL = ("https://www.indec.gob.ar/ftp/cuadros/poblacion/"
           "cnphv2022_resultados_provisionales.xlsx")
    path_xlsx = CACHE_DIR / "cnphv2022_provisionales.xlsx"
    if not path_xlsx.exists():
        try:
            r = requests.get(URL, timeout=60)
            r.raise_for_status()
            path_xlsx.write_bytes(r.content)
        except Exception:
            return {"femenino": 0.519, "masculino": 0.481}
    try:
        xl = pd.ExcelFile(path_xlsx)
        for sheet in xl.sheet_names:
            df_raw = pd.read_excel(path_xlsx, sheet_name=sheet, header=None)
            for i, row in df_raw.iterrows():
                vals = row.astype(str).str.lower().tolist()
                if any("var" in v for v in vals) and any("muj" in v for v in vals):
                    df_raw.columns = df_raw.iloc[i]
                    df_raw = df_raw.iloc[i+1:].reset_index(drop=True)
                    col_map = {}
                    for c in df_raw.columns:
                        cs = str(c).lower()
                        if "total" in cs:  col_map[c] = "total"
                        elif "var" in cs:  col_map[c] = "varon"
                        elif "muj" in cs:  col_map[c] = "mujer"
                    df_raw = df_raw.rename(columns=col_map)
                    if {"total", "varon", "mujer"}.issubset(df_raw.columns):
                        for col in ["total", "varon", "mujer"]:
                            df_raw[col] = pd.to_numeric(
                                df_raw[col].astype(str)
                                           .str.replace(r"[\.\s]", "", regex=True)
                                           .str.replace(",", ".", regex=False),
                                errors="coerce"
                            )
                        df_raw = df_raw.dropna(subset=["total"])
                        df_raw = df_raw[df_raw["total"] > 0]
                        total = df_raw["total"].sum()
                        return {
                            "masculino": round(df_raw["varon"].sum() / total, 4),
                            "femenino":  round(df_raw["mujer"].sum() / total, 4),
                        }
    except Exception:
        pass
    return {"femenino": 0.519, "masculino": 0.481}


def construir_targets(poblacion: str) -> dict:
    cache_file = CACHE_DIR / f"targets_{poblacion}.json"
    if cache_file.exists():
        with open(cache_file) as f:
            return json.load(f)
    targets = {
        "sexo":            obtener_sexo_desde_indec(),
        "edad_cat":        EDAD_POR_POBLACION[poblacion],
        "nivel_educativo": EDUCACION_POR_POBLACION[poblacion],
        "region":          REGION_POR_POBLACION[poblacion],
    }
    with open(cache_file, "w") as f:
        json.dump(targets, f, ensure_ascii=False, indent=2)
    return targets


def obtener_municipios(provincia: str) -> dict:
    cache_file = CACHE_DIR / f"municipios_{provincia}.json"
    if cache_file.exists():
        with open(cache_file) as f:
            return json.load(f)
    url = URLS_MUNICIPIOS[provincia]
    path_xlsx = CACHE_DIR / f"gl_{provincia}.xlsx"
    if not path_xlsx.exists():
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        path_xlsx.write_bytes(r.content)
    xl = pd.ExcelFile(path_xlsx)
    for sheet in xl.sheet_names:
        df_raw = pd.read_excel(path_xlsx, sheet_name=sheet, header=None)
        for i, row in df_raw.iterrows():
            vals = row.astype(str).str.lower().tolist()
            if any("gobierno" in v or "local" in v for v in vals) and any("pobl" in v for v in vals):
                df_raw.columns = df_raw.iloc[i]
                df_raw = df_raw.iloc[i+1:].reset_index(drop=True)
                col_map = {}
                for c in df_raw.columns:
                    cs = str(c).lower()
                    if "gobierno" in cs or "local" in cs or "nombre" in cs:
                        col_map[c] = "municipio"
                    elif "pobl" in cs and "particular" in cs:
                        col_map[c] = "poblacion"
                    elif "pobl" in cs and "municipio" not in col_map.values():
                        col_map[c] = "poblacion"
                df_raw = df_raw.rename(columns=col_map)
                if {"municipio", "poblacion"}.issubset(df_raw.columns):
                    df_raw["poblacion"] = pd.to_numeric(
                        df_raw["poblacion"].astype(str).str.replace(r"[\.\s]", "", regex=True),
                        errors="coerce"
                    )
                    df_raw = df_raw.dropna(subset=["municipio", "poblacion"])
                    df_raw = df_raw[df_raw["poblacion"] > 0]
                    df_raw["municipio"] = df_raw["municipio"].astype(str).str.strip()
                    total = df_raw["poblacion"].sum()
                    proporciones = {
                        row["municipio"]: round(row["poblacion"] / total, 6)
                        for _, row in df_raw.iterrows()
                    }
                    with open(cache_file, "w") as f:
                        json.dump(proporciones, f, ensure_ascii=False, indent=2)
                    return proporciones
    raise ValueError(f"No se pudo parsear el archivo de municipios para '{provincia}'.")


# ─────────────────────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────────────────────

@app.get("/")
def bienvenida():
    return {
        "estado": "API funcionando correctamente",
        "version": "2.0",
        "fuente": "INDEC — Censo Nacional 2022",
        "endpoints": {
            "/poblaciones": "Lista de poblaciones disponibles",
            "/targets/{nombre}": "Targets para una población",
            "/estratos/{nombre}": "Proporción por municipio (uso condicional)",
            "/docs": "Documentación interactiva",
        }
    }


@app.get("/poblaciones")
def listar_poblaciones():
    return {"poblaciones": POBLACIONES}


@app.get("/targets/{poblacion}")
def obtener_targets(poblacion: str):
    if poblacion not in POBLACIONES:
        raise HTTPException(status_code=404, detail={
            "error": f"Población '{poblacion}' no encontrada.",
            "opciones": list(POBLACIONES.keys()),
            "sugerencia": "Consulte /poblaciones para ver las opciones."
        })
    return {
        "poblacion": poblacion,
        "descripcion": POBLACIONES[poblacion],
        "fuente": "INDEC — Censo Nacional de Población 2022",
        "targets": construir_targets(poblacion),
    }


@app.get("/estratos/{provincia}")
def obtener_estratos(provincia: str):
    """
    Proporción de población por municipio dentro de la provincia.
    ADVERTENCIA: usar solo si el diseño muestral incluyó cuotas
    por municipio. Ver decisiones_metodologicas.md.
    """
    if provincia not in URLS_MUNICIPIOS:
        raise HTTPException(status_code=404, detail={
            "error": f"Provincia '{provincia}' no encontrada.",
            "opciones": list(URLS_MUNICIPIOS.keys()),
        })
    try:
        proporciones = obtener_municipios(provincia)
        return {
            "provincia": provincia,
            "descripcion": POBLACIONES.get(provincia, provincia),
            "fuente": "INDEC — Censo 2022, gobiernos locales",
            "n_municipios": len(proporciones),
            "advertencia": "Usar solo si el diseño muestral incluyó cuotas por municipio.",
            "estratos": proporciones,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
