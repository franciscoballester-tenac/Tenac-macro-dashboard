# -*- coding: utf-8 -*-
"""
Created on Tue Mar 10 11:11:06 2026

@author: Francisco
"""

import streamlit as st
import pandas as pd
import os
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import dropbox
import io
from dropbox.common import PathRoot

# --- SISTEMA DE CONTRASEÑA ---
def check_password():
    def password_entered():
        # Se usa .get() y no [] a proposito: si la app se reinicia con la pestaña
        # abierta, el browser puede mandar este callback a un proceso nuevo donde
        # el widget "password" todavia no existe, y con [] eso tiraba KeyError.
        if st.session_state.get("password", "") == "0220": # <-- CAMBIÁ ESTA CLAVE POR LA QUE QUIERAS
            st.session_state["password_correct"] = True
            st.session_state.pop("password", None)
        else:
            st.session_state["password_correct"] = False

    if "password_correct" not in st.session_state:
        st.text_input("🔒 Ingresá la contraseña para acceder al Dashboard:", type="password", on_change=password_entered, key="password")
        return False
    elif not st.session_state["password_correct"]:
        st.text_input("🔒 Ingresá la contraseña para acceder al Dashboard:", type="password", on_change=password_entered, key="password")
        st.error("Contraseña incorrecta. Intentá de nuevo.")
        return False
    return True

if not check_password():
    st.stop() # Esto frena la carga de los gráficos si no ponen la clave
# -----------------------------


# 1. Page Configuration
st.set_page_config(page_title="Tenac | Macro Dashboard", page_icon="📊", layout="wide")
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Raleway:ital,wght@0,300;0,400;0,500;0,600;0,700;1,400&display=swap');
* { font-family: 'Raleway', sans-serif !important; }
[data-testid="stSidebar"] { background-color: #3C3C3B !important; }
/* Evita que las listas de los selectbox/multiselect se desborden de la pantalla:
   se limitan a 45vh y hacen scroll interno. */
div[data-baseweb="popover"] ul[role="listbox"],
div[data-baseweb="popover"] ul[data-baseweb="menu"],
ul[data-testid="stSelectboxVirtualDropdown"],
div[data-baseweb="popover"] div[data-baseweb="menu"] {
    max-height: 45vh !important;
    overflow-y: auto !important;
}
</style>
""", unsafe_allow_html=True)
st.title("Tenac Macro Dashboard")

# 2. Base Paths y Conexión a Dropbox
USE_DROPBOX_API = "DROPBOX_APP_KEY" in st.secrets

@st.cache_resource
def get_dropbox_client():
    if USE_DROPBOX_API:
        dbx = dropbox.Dropbox(
            app_key=st.secrets["DROPBOX_APP_KEY"],
            app_secret=st.secrets["DROPBOX_APP_SECRET"],
            oauth2_refresh_token=st.secrets["DROPBOX_REFRESH_TOKEN"]
        )
        # Magia para cuentas de Dropbox Business (Team Space)
        try:
            account = dbx.users_get_current_account()
            root_ns = account.root_info.root_namespace_id
            dbx = dbx.with_path_root(PathRoot.root(root_ns))
        except Exception as e:
            print(f"Aviso de Dropbox Business: {e}")
            
        return dbx
    return None

def get_file(route, quiet=False):
    """Devuelve el archivo listo para leer. Ya sea desde la API (BytesIO) o ruta local."""
    if USE_DROPBOX_API:
        dbx = get_dropbox_client()
        # Aseguramos que la ruta tenga el formato correcto para la API de Dropbox
        dbx_path = "/" + str(route).replace("\\", "/").lstrip("/")
        try:
            _, res = dbx.files_download(dbx_path)
            return io.BytesIO(res.content)
        except Exception as e:
            if not quiet:
                st.error(f"Error descargando {dbx_path} de Dropbox: {e}")
            raise e
    else:
        return route

if USE_DROPBOX_API:
    DB_BASE_PATH = "RESEARCH/Database"
    ISO_PATH = "RESEARCH/Database/ISO_Master_Table.xlsx"
    MACRO_MONITOR_PATH = "RESEARCH/Main Monitors/Macro Monitors/Macro_Monitor_2.xlsx"
    LOGO_PATH = "RESEARCH/Database/Old/Claude/Logo.png"
    IT_POLITICS_PATH = "RESEARCH/Database/IT_Politics.xlsx"
    RATINGS_PATH     = "RESEARCH/Main Monitors/Pricing/ratings_monitor.xlsx"
    INFL_MONITOR_PATH = "RESEARCH/Main Monitors/Macro Monitors/Inflation monitor/Inflation_Monitor.xlsx"
else:
    def get_base_path():
        home = os.path.expanduser("~")
        possible_names = ['Tenacam Dropbox', 'Dropbox', 'Dropbox (Personal)']
        for name in possible_names:
            check_path = os.path.join(home, name)
            if os.path.exists(check_path):
                return check_path
        return os.path.join(home, 'Tenacam Dropbox')

    DROPBOX_PATH = get_base_path()
    DB_BASE_PATH = os.path.join(DROPBOX_PATH, "RESEARCH", "Database")
    ISO_PATH = os.path.join(DB_BASE_PATH, "ISO_Master_Table.xlsx")
    MACRO_MONITOR_PATH = os.path.join(DROPBOX_PATH, "RESEARCH", "Main Monitors", "Macro Monitors", "Macro_Monitor_2.xlsx")
    LOGO_PATH = os.path.join(DB_BASE_PATH, "Old", "Claude", "Logo.png")
    IT_POLITICS_PATH = os.path.join(DB_BASE_PATH, "IT_Politics.xlsx")
    RATINGS_PATH     = os.path.join(DROPBOX_PATH, "RESEARCH", "Main Monitors", "Pricing", "ratings_monitor.xlsx")
    INFL_MONITOR_PATH = os.path.join(DROPBOX_PATH, "RESEARCH", "Main Monitors", "Macro Monitors", "Inflation monitor", "Inflation_Monitor.xlsx")

# 3. MASTER DICTIONARY
DATABASES = {
    "Inflation": {
        "file": "IMF/IMF_CPI_Global_iData.xlsx",
        "iso_format": "ISO3",
        "source": "Local sources (Inflation Monitor), IMF where local is missing or older",
        "metrics": {
            "YoY":                                    {"sheet": "YoY",  "calc": None, "fmt": ".1f", "loader": "cpi"},
            "MoM sa":                                 {"sheet": "MoM",  "calc": None, "fmt": ".1f", "loader": "cpi"},
            "3m3m saar":                              {"sheet": "3m3m", "calc": None, "fmt": ".1f", "loader": "cpi"},
            "Core YoY":                               {"sheet": "Core_YoY",  "calc": None, "fmt": ".1f", "loader": "cpi"},
            "Core MoM sa":                            {"sheet": "Core_MoM",  "calc": None, "fmt": ".1f", "loader": "cpi"},
            "Core 3m3m saar":                         {"sheet": "Core_3m3m", "calc": None, "fmt": ".1f", "loader": "cpi"},
            "Deviation from IT Center (pp)":          {"sheet": "YoY",  "calc": None, "fmt": ".1f", "loader": "it_deviation"},
            "Deviation from IT Center 3m3m (pp)":     {"sheet": "3m3m", "calc": None, "fmt": ".1f", "loader": "it_deviation_3m3m"}
        }
    },
    "Gross Domestic Product (GDP)": {
        "file": "IMF/IMF_GDP_Global_iData.xlsx",
        "iso_format": "ISO3",
        "source": "IMF",
        "metrics": {
            "GDP YoY (Year-over-Year)":    {"sheet": "GDP_NSA", "calc": "yoy_quarterly", "fmt": ".1f"},
            "GDP QoQ saar":                {"sheet": "GDP_SA",  "calc": "qoq_saar",      "fmt": ".1f"}
        }
    },
    "Balance of Payments (BOP)": {
        "file": "IMF/IMF_BOP_Global_iData.xlsx",
        "iso_format": "ISO3",
        "source": "IMF",
        "metrics": {
            "Current Account (USD millions, 4Q rolling sum)": {"sheet": "Current_Account", "calc": "roll_4q_sum_div_1m",  "fmt": ".0f"},
            "Current Account (% of GDP, 4Q rolling sum)":    {"sheet": "Current_Account", "calc": "roll_4q_sum_to_gdp",  "fmt": ".1f"},
            "Net FDI (USD millions, 4Q rolling sum)":         {"sheet": "FDI_Net",         "calc": "roll_4q_sum_div_1m",  "fmt": ".0f"},
            "Net FDI (% of GDP, 4Q rolling sum)":            {"sheet": "FDI_Net",         "calc": "roll_4q_sum_to_gdp",  "fmt": ".1f"}
        }
    },
    "International Reserves": {
        "file": "IMF/IMF_Reserves_Global_iData.xlsx",
        "iso_format": "ISO3",
        "source": "IMF",
        "metrics": {
            "Reserves (USD millions)":          {"sheet": "Reserves",       "calc": "div_1m",         "fmt": ".0f"},
            "Reserves ex. gold (USD millions)": {"sheet": "Reserves_ex_Gold","calc": "div_1m",        "fmt": ".0f"},
            "Reserves (% of GDP)":              {"sheet": "Reserves",       "calc": "reserves_to_gdp","fmt": ".1f"},
            "Reserves ex. gold (% of GDP)":     {"sheet": "Reserves_ex_Gold","calc": "reserves_to_gdp","fmt": ".1f"}
        }
    },
    "Fiscal Monitor (FM)": {
        "file": "IMF/IMF_FM_Global_iData.xlsx",
        "iso_format": "ISO3",
        "source": "IMF",
        "metrics": {
            "Revenue (% of GDP)": {"sheet": "Revenue", "calc": None, "fmt": ".1f", "drop_projections": True},
            "Expenditure (% of GDP)": {"sheet": "Expenditure", "calc": None, "fmt": ".1f", "drop_projections": True},
            "Gross Debt (% of GDP)": {"sheet": "Gross Debt", "calc": None, "fmt": ".1f", "drop_projections": True},
            "Overall Balance (% of GDP)": {"sheet": "Net Lending", "calc": None, "fmt": ".1f", "drop_projections": True},
            "Primary Balance (% of GDP)": {"sheet": "Primary Balance", "calc": None, "fmt": ".1f", "drop_projections": True}
        }
    },
    "Energy Net Exports": {
        "file": "UN - Comtrade/energy_net_exports.xlsx",
        "iso_format": "ISO3",
        "source": "UN Comtrade",
        "metrics": {
            "Total Energy Net Exports (% of GDP)": {"sheet": "Energy Net Exp USD", "calc": "annual_to_gdp", "fmt": ".1f"},
            "Oil Net Exports (% of GDP)":          {"sheet": "Oil Net Exp USD",    "calc": "annual_to_gdp", "fmt": ".1f"},
            "Natural Gas Net Exports (% of GDP)":  {"sheet": "Nat Gas Net Exp USD","calc": "annual_to_gdp", "fmt": ".1f"}
        }
    },
    "Commodity Terms of Trade (IMF)": {
        "file": "IMF/IMF_CTOT_Global_iData.xlsx",
        "iso_format": "ISO3",
        "source": "IMF",
        "metrics": {
            "Terms of Trade (10Y avg = 100)": {"sheet": "Terms_of_Trade", "calc": "reer_10y_avg", "fmt": ".1f", "change": "rel"},
            "Terms of Trade Var YoY (%)":     {"sheet": "Terms_of_Trade", "calc": "yoy_monthly",  "fmt": ".1f"}
        }
    },
    "Commodity Terms of Trade (Citi)": {
        "file": "Citi/TOT_citi.xlsm",
        "iso_format": "ISO3",
        "loader": "citi_tot",
        "source": "Citi",
        "metrics": {
            "Commodity TOT (Level)":   {"sheet": "Data", "calc": None,          "fmt": ".1f"},
            "Commodity TOT YoY (%)":   {"sheet": "Data", "calc": "yoy_monthly", "fmt": ".1f"}
        }
    },
    "Monetary Policy Rate": {
        "file": "Tasas_Compiladas_Master.xlsx",
        "iso_format": "ISO2",
        "source": "BIS/Bloomberg",
        "metrics": {
            "Policy Rate (%)":         {"sheet": "Sheet1", "calc": None,            "fmt": ".2f"},
            "Real MPR (%)":            {"sheet": "Sheet1", "calc": "real_mpr",      "fmt": ".2f"},
            "Real MPR vs 3m3m (%)":    {"sheet": "Sheet1", "calc": "real_mpr_3m3m", "fmt": ".2f"}
        }
    },
    "Real Effective Exchange Rate": {
        "file": "REER_Compilado_BIS_IMF.xlsx",
        "iso_format": "ISO3",
        "source": "BIS/IMF",
        "metrics": {
            "REER Broad (10Y avg = 100)": {"sheet": "REER", "calc": "reer_10y_avg", "fmt": ".1f", "change": "rel"},
            "REER Var YoY (%)":           {"sheet": "YoY",  "calc": None,           "fmt": ".1f"}
        }
    },
    "FX": {
        "file": "Yahoo/Yahoo_Prices.xlsx",
        "iso_format": "ISO3",
        "loader": "yahoo_fx",
        "source": "Yahoo Finance",
        "metrics": {
            "FX Spot (daily)":  {"sheet": "FX", "calc": None,     "fmt": ".2f", "change": "rel"},
            "FX Var MoM (%)":   {"sheet": "FX", "calc": "fx_mom", "fmt": ".1f"},
            "FX Var YoY (%)":   {"sheet": "FX", "calc": "fx_yoy", "fmt": ".1f"}
        }
    },
    "MSCI Country ETFs": {
        "file": "Yahoo/Yahoo_Prices.xlsx",
        "iso_format": "ISO3",
        "loader": "yahoo_msci",
        "source": "Yahoo Finance / iShares",
        "metrics": {
            "ETF Price (USD)":    {"sheet": "MSCI", "calc": None,     "fmt": ".2f", "change": "rel"},
            "ETF Return MoM (%)": {"sheet": "MSCI", "calc": "fx_mom", "fmt": ".1f"},
            "ETF Return YoY (%)": {"sheet": "MSCI", "calc": "fx_yoy", "fmt": ".1f"},
        }
    },
    "NDF Implied Depreciation (12M)": {
        "file": "BBG/BBG_withformulas.xlsm",
        "iso_format": "ISO3",
        "loader": "bbg_ndf",
        "source": "Bloomberg",
        "metrics": {
            "NDF/Spot - 1 (%)": {"sheet": "Daily_val", "calc": None, "fmt": ".1f"}
        }
    },
    "Local Currency 10Y Yield": {
        "file": "BBG/BBG_withformulas.xlsm",
        "iso_format": "ISO3",
        "loader": "bbg_lc10y",
        "source": "Bloomberg",
        "metrics": {
            "10Y Yield (%)": {"sheet": "Daily_val", "calc": None, "fmt": ".2f"}
        }
    },
    "EM Spreads (10Y)": {
        "file": "BBG/em_spreads_10Y.xlsx",
        "iso_format": "ISO2",
        "loader": "em_spreads",
        "source": "Bloomberg",
        "metrics": {
            "10Y Spread (bps)": {"sheet": "data", "calc": None, "fmt": ".0f"}
        }
    },
    "Sovereign CDS (5Y)": {
        "file": "Citi/CDS.xlsx",
        "iso_format": "ISO3",
        "loader": "citi_cds",
        "source": "Citi Velocity",
        "metrics": {
            "5Y CDS (bps)": {"sheet": "5Y", "calc": None, "fmt": ".0f"}
        }
    },
    "EMBI (JPM)": {
        "file": "EMBI/EMBI Div.xlsx",
        "iso_format": "ISO3",
        "loader": "embi",
        "source": "JPMorgan EMBIG Diversified / Bloomberg",
        "metrics": {
            "EMBI Spread (bps)": {"sheet": "SPREAD_WORST_DURTN_WEIGHTED", "calc": None, "fmt": ".0f"}
        }
    },
    "Inflation Target Deviation": {
        "file": "IMF/IMF_CPI_Global_iData.xlsx",
        "iso_format": "ISO3",
        "loader": "it_deviation",
        "source": "IMF / Own calculation",
        "metrics": {
            "Deviation from IT Center (pp)": {"sheet": "YoY", "calc": None, "fmt": ".1f"}
        }
    },
    "Inflation Target Deviation (3m3m)": {
        "file": "IMF/IMF_CPI_Global_iData.xlsx",
        "iso_format": "ISO3",
        "loader": "it_deviation_3m3m",
        "source": "IMF / Own calculation",
        "metrics": {
            "Deviation from IT Center 3m3m (pp)": {"sheet": "3m3m", "calc": None, "fmt": ".1f"}
        }
    }
}

# Cross Variable: grouped variable menu
CV_VARIABLES = {
    "Inflation": [
        ("YoY",                        "Inflation",                          "YoY"),
        ("3m3m saar",                  "Inflation",                          "3m3m saar"),
        ("MoM sa",                     "Inflation",                          "MoM sa"),
        ("Core YoY",                   "Inflation",                          "Core YoY"),
        ("Core 3m3m saar",             "Inflation",                          "Core 3m3m saar"),
        ("Core MoM sa",                "Inflation",                          "Core MoM sa"),
        ("Deviation from target",      "Inflation Target Deviation",         "Deviation from IT Center (pp)"),
        ("Dev. from target (3m3m)",    "Inflation Target Deviation (3m3m)",  "Deviation from IT Center 3m3m (pp)"),
    ],
    "Growth": [
        ("YoY",      "Gross Domestic Product (GDP)", "GDP YoY (Year-over-Year)"),
        ("QoQ saar", "Gross Domestic Product (GDP)", "GDP QoQ saar"),
    ],
    "External": [
        ("Current Account (% GDP)",          "Balance of Payments (BOP)", "Current Account (% of GDP, 4Q rolling sum)"),
        ("FDI (% GDP)",                      "Balance of Payments (BOP)", "Net FDI (% of GDP, 4Q rolling sum)"),
        ("Reserves (% GDP)",                 "International Reserves",    "Reserves (% of GDP)"),
        ("Energy Net Exports (% GDP)",       "Energy Net Exports",        "Total Energy Net Exports (% of GDP)"),
        ("Oil Net Exports (% GDP)",          "Energy Net Exports",        "Oil Net Exports (% of GDP)"),
        ("Natural Gas Net Exports (% GDP)",  "Energy Net Exports",        "Natural Gas Net Exports (% of GDP)"),
    ],
    "Fiscal": [
        ("Revenue (% GDP)",         "Fiscal Monitor (FM)", "Revenue (% of GDP)"),
        ("Expenditure (% GDP)",     "Fiscal Monitor (FM)", "Expenditure (% of GDP)"),
        ("Gross Debt (% GDP)",      "Fiscal Monitor (FM)", "Gross Debt (% of GDP)"),
        ("Overall Balance (% GDP)", "Fiscal Monitor (FM)", "Overall Balance (% of GDP)"),
        ("Primary Balance (% GDP)", "Fiscal Monitor (FM)", "Primary Balance (% of GDP)"),
    ],
    "Terms of Trade": [
        ("ToT IMF (10Y avg = 100)", "Commodity Terms of Trade (IMF)", "Terms of Trade (10Y avg = 100)"),
        ("ToT IMF Var YoY (%)",     "Commodity Terms of Trade (IMF)", "Terms of Trade Var YoY (%)"),
        ("ToT Citi (Level)",        "Commodity Terms of Trade (Citi)", "Commodity TOT (Level)"),
        ("ToT Citi YoY (%)",        "Commodity Terms of Trade (Citi)", "Commodity TOT YoY (%)"),
    ],
    "Monetary Policy": [
        ("Policy Rate (%)",      "Monetary Policy Rate", "Policy Rate (%)"),
        ("Real MPR (%)",         "Monetary Policy Rate", "Real MPR (%)"),
        ("Real MPR vs 3m3m (%)", "Monetary Policy Rate", "Real MPR vs 3m3m (%)"),
    ],
    "Exchange Rates": [
        ("FX Spot (Level)",    "FX",                          "FX Spot (daily)"),
        ("FX MoM (%)",         "FX",                          "FX Var MoM (%)"),
        ("FX YoY (%)",         "FX",                          "FX Var YoY (%)"),
        ("REER (10Y avg=100)", "Real Effective Exchange Rate", "REER Broad (10Y avg = 100)"),
        ("REER YoY (%)",       "Real Effective Exchange Rate", "REER Var YoY (%)"),
    ],
    "Financial": [
        ("EM Spreads (bps)",          "EM Spreads (10Y)",            "10Y Spread (bps)"),
        ("Sovereign CDS 5Y (bps)",    "Sovereign CDS (5Y)",          "5Y CDS (bps)"),
        ("EMBI Spread (bps)",         "EMBI (JPM)",                  "EMBI Spread (bps)"),
        ("LC 10Y Yield (%)",          "Local Currency 10Y Yield",    "10Y Yield (%)"),
        ("NDF Implied Dep. 12M (%)",  "NDF Implied Depreciation (12M)", "NDF/Spot - 1 (%)"),
        ("MSCI ETF Return MoM (%)",   "MSCI Country ETFs",           "ETF Return MoM (%)"),
        ("MSCI ETF Return YoY (%)",   "MSCI Country ETFs",           "ETF Return YoY (%)"),
    ],
}

# 4. Category grouping for the sidebar
CATEGORY_GROUPS = {
    "Macro":             ["Inflation", "Gross Domestic Product (GDP)"],
    "Fiscal":            ["Fiscal Monitor (FM)"],
    "External Sector":   ["Balance of Payments (BOP)", "International Reserves", "Energy Net Exports", "Commodity Terms of Trade (IMF)", "Commodity Terms of Trade (Citi)"],
    "Monetary Policy":   ["Monetary Policy Rate"],
    "Exchange Rates":    ["Real Effective Exchange Rate", "FX"],
    "Financial Markets": ["NDF Implied Depreciation (12M)", "Local Currency 10Y Yield", "EM Spreads (10Y)", "Sovereign CDS (5Y)", "EMBI (JPM)", "MSCI Country ETFs"],
}

# Tenac brand color sequence
TENAC_COLORS = ["#6BBC88", "#3245B9", "#ED483F", "#4EA72E", "#A02B93", "#0E2841", "#467886", "#96607D", "#E8E8E8", "#414042"]

def _rgba(hex_color, alpha):
    r, g, b = int(hex_color[1:3], 16), int(hex_color[3:5], 16), int(hex_color[5:7], 16)
    return f"rgba({r},{g},{b},{alpha})"

import plotly.io as pio                                                                                                              
pio.templates["tenac"] = go.layout.Template(layout=go.Layout(font=dict(size=14)))
pio.templates.default = "plotly_dark+tenac"


COUNTRY_VIEW_METRICS = [
    ("Macro",    "GDP Growth YoY (%)",          "Gross Domestic Product (GDP)",   "GDP YoY (Year-over-Year)",                      ".1f"),
    ("Macro",    "Inflation YoY (%)",            "Inflation",                      "YoY",                                           ".1f"),
    ("Macro",    "Core Inflation YoY (%)",       "Inflation",                      "Core YoY",                                      ".1f"),
    ("Macro",    "IT Deviation (pp)",            "Inflation Target Deviation",     "Deviation from IT Center (pp)",                 ".1f"),
    ("Fiscal",   "Primary Balance (% GDP)",      "Fiscal Monitor (FM)",            "Primary Balance (% of GDP)",                    ".1f"),
    ("Fiscal",   "Overall Balance (% GDP)",      "Fiscal Monitor (FM)",            "Overall Balance (% of GDP)",                    ".1f"),
    ("Fiscal",   "Gross Debt (% GDP)",           "Fiscal Monitor (FM)",            "Gross Debt (% of GDP)",                         ".1f"),
    ("External", "Current Account (% GDP)",      "Balance of Payments (BOP)",      "Current Account (% of GDP, 4Q rolling sum)",    ".1f"),
    ("External", "Net FDI (% GDP)",              "Balance of Payments (BOP)",      "Net FDI (% of GDP, 4Q rolling sum)",            ".1f"),
    ("External", "Reserves (% GDP)",             "International Reserves",         "Reserves (% of GDP)",                           ".1f"),
    ("External", "Energy Net Exports (% GDP)",   "Energy Net Exports",             "Total Energy Net Exports (% of GDP)",           ".1f"),
    ("External", "Commodity ToT YoY (IMF)",      "Commodity Terms of Trade (IMF)", "Terms of Trade Var YoY (%)",                    ".1f"),
    ("External", "Commodity ToT YoY (Citi)",     "Commodity Terms of Trade (Citi)", "Commodity TOT YoY (%)",                        ".1f"),
    ("Monetary", "Policy Rate (%)",              "Monetary Policy Rate",           "Policy Rate (%)",                               ".2f"),
    ("Monetary", "Real MPR (%)",                 "Monetary Policy Rate",           "Real MPR (%)",                                  ".2f"),
    ("FX",       "REER (10Y avg = 100)",         "Real Effective Exchange Rate",   "REER Broad (10Y avg = 100)",                    ".1f"),
    ("FX",       "FX YoY (%)",                   "FX",                             "FX Var YoY (%)",                                ".1f"),
    ("Financial","NDF Implied Dep. (%)",         "NDF Implied Depreciation (12M)", "NDF/Spot - 1 (%)",                              ".1f"),
    ("Financial","LC 10Y Yield (%)",             "Local Currency 10Y Yield",       "10Y Yield (%)",                                 ".2f"),
    ("Financial","EM Spread (bps)",              "EM Spreads (10Y)",               "10Y Spread (bps)",                              ".0f"),
    ("Financial","Sovereign CDS 5Y (bps)",       "Sovereign CDS (5Y)",             "5Y CDS (bps)",                                  ".0f"),
    ("Financial","EMBI Spread (bps)",            "EMBI (JPM)",                     "EMBI Spread (bps)",                             ".0f"),
]

# Valuation view: los activos que se comparan contra su propia historia.
#   direction  = "high" -> valor alto significa CARO (REER apreciado, ETF arriba)
#                "low"  -> valor alto significa BARATO (FX debil, spread ancho)
#   trend_warn = True   -> serie nominal que puede tener drift estructural (alta
#                          inflacion), donde el percentil no es senal de mean reversion.
#
# Filas RELATIVAS: en lugar del nivel se evalua el ratio contra un benchmark, asi se
# separa lo idiosincratico del movimiento del mercado (un spread puede estar en minimos
# de 10 anios solo porque comprimio todo el asset class).
#   bench_col   -> columna del MISMO DataFrame que hace de benchmark (el EMBI global
#                  viene como una columna mas en EMBI Div.xlsx)
#   bench_yahoo -> codigo de la hoja MSCI_Agg de Yahoo_Prices (EM, ACWI, LATAM, ...)
#   bench_op    -> "diff" (resta, para spreads y tasas: es la cantidad tradeable, el P&L
#                  de estar largo el pais contra short el benchmark) o "ratio" (default,
#                  para precios como los ETF, donde una resta no significa nada).
#                  Limitacion conocida de "diff": su escala depende del nivel del
#                  benchmark, asi que en creditos que cotizan muy por dentro del indice
#                  el percentil se contamina. Chile tiene corr(diff, EMBI global) = -0.93:
#                  su resta esta en el maximo de 10 anios solo porque el indice esta en
#                  minimos, no porque Chile se haya abaratado. Cuando el nivel del
#                  benchmark se movio mucho en la ventana, leer la resta con esa reserva.
#   bench_scale -> factor sobre el resultado (100 para pasar de puntos porcentuales a bps)
VALUATION_SPECS = [
    dict(label="REER (10Y avg = 100)", db="Real Effective Exchange Rate",
         metric="REER Broad (10Y avg = 100)", fmt=".1f", direction="high", trend_warn=False,
         note="Tipo de cambio real efectivo. Valor alto = moneda apreciada en terminos reales = caro."),
    dict(label="MSCI ETF (USD)", db="MSCI Country ETFs", metric="ETF Price (USD)",
         fmt=".2f", direction="high", trend_warn=False,
         note="ETF de pais en USD (iShares). Valor alto = equity caro."),
    dict(label="MSCI vs EM (x)", db="MSCI Country ETFs", metric="ETF Price (USD)",
         fmt=".3f", direction="high", trend_warn=False, bench_yahoo="EM",
         note="ETF del pais dividido el ETF de EM (EEM). Ratio alto = el equity del pais "
              "esta caro CONTRA el asset class, no solo contra su propio nivel."),
    dict(label="EMBI Spread (bps)", db="EMBI (JPM)", metric="EMBI Spread (bps)",
         fmt=".0f", direction="low", trend_warn=False,
         note="Spread soberano en bps. Spread ancho = credito barato."),
    dict(label="EMBI − Global (bps)", db="EMBI (JPM)", metric="EMBI Spread (bps)",
         fmt="+.0f", direction="low", trend_warn=False, bench_col="EMBI", bench_op="diff",
         note="Spread del pais MENOS el EMBI global, en bps. Es la cantidad tradeable: el "
              "P&L de estar largo el pais contra short el indice. Negativo = el pais cotiza "
              "por dentro del indice. Ojo que su escala depende del nivel del indice, asi "
              "que en creditos muy apretados (Chile, Peru) el percentil se contamina — para "
              "valuacion leer el ratio."),
    dict(label="CDS 5Y (bps)", db="Sovereign CDS (5Y)", metric="5Y CDS (bps)",
         fmt=".0f", direction="low", trend_warn=False,
         note="CDS soberano a 5 anios en bps. CDS ancho = proteccion cara = credito barato."),
    dict(label="LC 10Y Yield (%)", db="Local Currency 10Y Yield", metric="10Y Yield (%)",
         fmt=".2f", direction="low", trend_warn=False,
         note="Tasa del bono local a 10 anios. Yield alto = precio del bono bajo = barato."),
    dict(label="LC 10Y − UST (bps)", db="Local Currency 10Y Yield", metric="10Y Yield (%)",
         fmt="+.0f", direction="low", trend_warn=False,
         bench_col="United States", bench_op="diff", bench_scale=100,
         note="Tasa local a 10 anios menos el UST 10Y (USGG10YR), en bps. Spread ancho = "
              "el bono local paga mas sobre Treasuries. Tener presente que el gap esta "
              "dominado por el diferencial de inflacion y depreciacion esperada, no por "
              "riesgo de credito — el credito en dolares es el EMBI."),
]

# 5. Country groups
COUNTRY_GROUPS = {
    "All":          [], 
    "EM":           ["ARG","BRA","CHL","COL","MEX","PER","URY","PRY","BOL","CRI","DOM","GTM","HND","JAM","PAN","TTO","SLV",
                     "ECU","NIC","GUY","SUR","BLZ","HTI","BRB","ATG","DMA","GRD","LCA","VCT","KNA","VEN",
                     "POL","HUN","CZE","ROU","SRB","UKR","TUR","RUS","BGR","ALB","MKD","MNE","MDA","BIH","BLR","KOS","GEO","AZE",
                     "ZAF","NGA","GHA","KEN","TZA","EGY","MAR","CIV","ETH","AGO","CMR","TUN","DZA","SDN","MOZ","ZMB","ZWE",
                     "UGA","RWA","SEN","COD","COG","GAB","GNQ","BWA","NAM","MUS","MLI","NER","BFA","GIN","GMB","SLE",
                     "LBR","TGO","BEN","SOM","DJI","MWI","LSO","SWZ","CPV","SYC","GNB","BDI",
                     "CHN","IND","IDN","KOR","MYS","PHL","THA","VNM","PAK","LKA","KAZ","UZB","ARM","MNG",
                     "BGD","KHM","MMR","NPL","LAO","KGZ","TJK","BRN","MDV","TLS",
                     "SAU","QAT","OMN","BHR","ARE","KWT","JOR","IRN","IRQ","LBN","YEM"],
    "DM":           ["USA","CAN","GBR","DEU","FRA","ITA","ESP","NLD","BEL","CHE","SWE","NOR","DNK","FIN","AUT","PRT","IRL","GRC",
                     "JPN","AUS","NZL","SGP","HKG","ISR",
                     "HRV","SVK","SVN","EST","LVA","LTU","CYP","MLT","LUX","ISL"],
    "Latam":        ["ARG","BRA","CHL","COL","MEX","PER","URY","PRY","BOL","ECU","VEN","GUY","SUR"],
    "C. America & Carib.": ["CRI","DOM","GTM","HND","JAM","PAN","TTO","SLV","NIC","BLZ","HTI",
                            "BRB","ATG","DMA","GRD","LCA","VCT","KNA","ABW","CUW","SXM","VGB","MSR"],
    "EM Europe":    ["POL","HUN","CZE","ROU","SRB","UKR","TUR","RUS","BGR","ALB","MKD","MNE","MDA","BIH","BLR","KOS","GEO","AZE"],
    "Middle East":  ["SAU","QAT","OMN","BHR","ARE","KWT","JOR","ISR","IRN","IRQ","LBN","SYR","YEM","DZA","LBY","WBG"],
    "Africa":       ["ZAF","NGA","GHA","KEN","TZA","EGY","MAR","CIV","ETH","AGO","CMR","TUN","DZA","SDN","SSD","MOZ","ZMB",
                     "ZWE","UGA","RWA","SEN","COD","COG","GAB","GNQ","BWA","NAM","MUS","MLI","NER","BFA","GIN","GMB",
                     "SLE","LBR","TGO","BEN","CAF","SOM","DJI","MWI","LSO","SWZ","STP","CPV","COM","SYC","GNB","BDI","LBY"],
    "EM Asia":      ["CHN","IND","IDN","KOR","MYS","PHL","THA","VNM","PAK","LKA","KAZ","UZB","ARM","MNG",
                     "BGD","KHM","MMR","NPL","LAO","KGZ","TJK","BRN","MDV","TLS","BTN","FJI","MNG"],
    "DM Europe":    ["GBR","DEU","FRA","ITA","ESP","NLD","BEL","CHE","SWE","NOR","DNK","FIN","AUT","PRT","IRL","GRC",
                     "HRV","SVK","SVN","EST","LVA","LTU","CYP","MLT","LUX","ISL"],
    "DM Asia-Pac":  ["JPN","AUS","NZL","SGP","HKG"],
    "DM Americas":  ["USA","CAN"],
}

# Group category taxonomy for the tiered selector
GROUP_CATEGORIES = {
    "Broad":      ["All", "EM", "DM"],
    "Geographic": ["Latam", "C. America & Carib.", "EM Europe", "Middle East",
                   "Africa", "EM Asia", "DM Europe", "DM Asia-Pac", "DM Americas"],
    "Tradeable":  ["Any Tradeable", "Has FX Data", "Has MSCI Data", "Has NDF Data", "Has LC Yield", "Has EM Spread"],
    "Credit Rating": [],   # populated at runtime after loading FI Monitor
    "FX Regime":  [],      # populated at runtime desde la hoja FX de Yahoo_Prices
}

# ── Regimen cambiario: definicion ad hoc a partir de la hoja FX ───────────────
# No existe una lista oficial de "floaters" en la base, asi que la inferimos de
# como se mueve el tipo de cambio. Tres estadisticos sobre una ventana movil:
#
#   vol      Volatilidad anualizada (%) de las variaciones mensuales del FX.
#            El nivel mensual se toma como la MEDIANA del mes, no el cierre:
#            Yahoo mete ticks sueltos malos (QAT pasa de 3.639 a 3.504 y vuelve
#            al dia siguiente) que inflan cualquier desvio estandar diario. La
#            mediana mensual los ignora por construccion.
#   two_way  min(% de meses de apreciacion, % de meses de depreciacion). Un
#            float se mueve para los dos lados; un crawl o una devaluacion
#            administrada se mueve para uno solo aunque tenga vol alta (TUR,
#            ARG, VEN, BOL pasan el filtro de vol pero no este).
#   still    % de dias sin cambio (|var| < 0.05%). Delata la tablita: si el BC
#            fija el precio, muchos dias repiten exactamente el mismo numero.
#
# Ancla: la vol se mide contra el USD salvo que la moneda se mueva claramente
# menos contra el EUR (DNK, SRB, ROU estan clavadas al euro, asi que contra el
# dolar parecen flotar). Solo se reasigna el ancla si la vol contra el EUR es
# de nivel peg (< peg_vol), para no confundir correlacion con paridad fija.
FX_REGIME_DEFAULTS = {
    "years":     3,      # ventana de estimacion
    "float_vol": 4.5,    # vol anualizada minima para llamarlo floater
    "peg_vol":   2.0,    # por debajo de esto es peg
    "still_peg": 50.0,   # % de dias sin cambio que alcanza para peg por si solo
    "two_way":   15.0,   # min% de meses en la direccion menos frecuente
}
FX_REGIME_ORDER = ["Floaters", "Managed", "Crawl / Step-deval", "Pegged"]
FX_REGIME_MIN_OBS   = 18   # retornos mensuales minimos para estimar una vol
FX_REGIME_MIN_YEARS = 2    # ventana minima que puede juntar esos 18 retornos

# S&P rating scale, best → worst quality
RATING_ORDER = [
    "AAA",
    "AA+", "AA", "AA-",
    "A+",  "A",  "A-",
    "BBB+", "BBB", "BBB-",
    "BB+",  "BB",  "BB-",
    "B+",   "B",   "B-",
    "CCC+", "CCC", "CCC-",
    "CC", "C", "SD", "RD", "D",
]

def _resolve_group(group_name, iso3_map, available):
    """Map a COUNTRY_GROUPS key to a list of country names present in `available`."""
    if group_name == "All":
        return list(available)
    names = []
    for code in COUNTRY_GROUPS.get(group_name, []):
        mapped = iso3_map.get(code)        # geographic groups store ISO3 codes
        if mapped and mapped in available:
            names.append(mapped)
        elif code in available:            # tradeable groups store country names directly
            names.append(code)
    return names

# ─────────────────────────────────────────────
# Helper: detecta cuántas filas de metadata saltar
# ─────────────────────────────────────────────
def _get_skiprows(source, sheet_name=0):
    """Detecta dinámicamente skiprows para archivos con o sin metadata header."""
    _meta = {'description', 'source', 'unit', 'frequency', 'sa'}
    if hasattr(source, 'seek'):
        source.seek(0)
    _peek = pd.read_excel(source, sheet_name=sheet_name, nrows=10, header=None)
    if hasattr(source, 'seek'):
        source.seek(0)
    return next((i for i, v in enumerate(_peek.iloc[:, 0]) if str(v).strip().lower() not in _meta), 0)

# ─────────────────────────────────────────────
# Helper: formatea una fecha segun la frecuencia de la serie
#   anual -> "2025" · trimestral -> "3Q-25" · mensual/diaria -> "Jul 2025"
# La frecuencia se infiere del espaciado mediano entre fechas del indice.
# ─────────────────────────────────────────────
def _fmt_period(date, series_index=None):
    date = pd.Timestamp(date)
    med = None
    if series_index is not None:
        idx = pd.DatetimeIndex(pd.Series(series_index).dropna()).sort_values()
        if len(idx) >= 3:
            diffs = idx.to_series().diff().dropna().dt.days
            if not diffs.empty:
                med = diffs.median()
    if med is not None and med >= 300:                 # anual
        return str(date.year)
    if med is not None and 60 <= med < 300:            # trimestral
        return f"{(date.month - 1) // 3 + 1}Q-{str(date.year)[2:]}"
    if date.month == 1 and date.day == 1:              # sin frecuencia clara: anual si es 1-ene
        return str(date.year)
    return date.strftime("%b %Y")                       # mensual / diaria

# 5. Cached loading functions
@st.cache_data
def load_iso_mapping(iso_route):
    try:
        df_iso = pd.read_excel(get_file(iso_route), usecols="A:C")
        df_iso = df_iso.astype(str).apply(lambda x: x.str.strip())
        iso3_map = dict(zip(df_iso.iloc[:, 1], df_iso.iloc[:, 0]))
        iso2_map = dict(zip(df_iso.iloc[:, 2], df_iso.iloc[:, 0]))
        return {"ISO3": iso3_map, "ISO2": iso2_map}
    except Exception as e:
        st.sidebar.warning(f"⚠️ Could not read ISO table: {e}")
        return {"ISO3": {}, "ISO2": {}}

@st.cache_data
def load_and_transform_data(route, sheet, iso_mapping, iso_format, calc_type=None, gdp_route=None, drop_projections=False):
    source = get_file(route)
    _skip = _get_skiprows(source, sheet)
    df = pd.read_excel(source, sheet_name=sheet, index_col=0, skiprows=_skip)

    df = df[df.index.notna()]
    if pd.api.types.is_numeric_dtype(df.index):
        df.index = pd.to_datetime(df.index.astype(int).astype(str))
    else:
        df.index = pd.to_datetime(df.index)
        
    df = df.sort_index()
    df.columns = [str(c).strip() for c in df.columns]

    if drop_projections:
        current_year = pd.Timestamp.now().year
        df = df[df.index.year < current_year]

    if calc_type == "yoy_quarterly":
        df = ((df / df.shift(4)) - 1) * 100
    elif calc_type == "qoq_saar":
        df = (((df / df.shift(1)) ** 4) - 1) * 100
    elif calc_type == "div_1m":
        df = df / 1_000_000
    elif calc_type == "roll_4q_sum_div_1m":
        df = df.rolling(window=4).sum() / 1_000_000
    elif calc_type == "reer_10y_avg":
        ref_mean = df.tail(120).mean()
        df = (df / ref_mean) * 100
    elif calc_type == "yoy_monthly":
        df = df.pct_change(12) * 100
    elif calc_type in ["reserves_to_gdp", "roll_4q_sum_to_gdp", "annual_to_gdp"]:
        df_target = df.rolling(window=4).sum() if calc_type == "roll_4q_sum_to_gdp" else df
        if gdp_route:
            try:
                df_gdp = pd.read_excel(get_file(gdp_route), sheet_name="GDP_USD")
                df_gdp = df_gdp.set_index('ISO')
                df_gdp.index = [str(i).strip() for i in df_gdp.index]
                year_cols = [c for c in df_gdp.columns if str(c).isdigit()]
                df_gdp_years = df_gdp[year_cols].copy()
                df_gdp_years.columns = df_gdp_years.columns.astype(int)
                df_gdp_years = df_gdp_years.apply(pd.to_numeric, errors="coerce")

                # Normalizar unidades del GDP a USD absolutos. El Macro Monitor cambio
                # en algun momento de USD a USD miles de millones; los numeradores
                # (reservas, CA, FDI, energia) estan en USD absolutos, asi que
                # detectamos la escala del GDP (ancla = USA) y lo llevamos a USD abs.
                _anchor = None
                if "USA" in df_gdp_years.index:
                    _usa = df_gdp_years.loc["USA"]
                    if isinstance(_usa, pd.DataFrame):
                        _usa = _usa.iloc[0]
                    _usa = _usa.dropna()
                    if not _usa.empty:
                        _anchor = float(_usa.max())
                if _anchor is None:
                    _anchor = float(df_gdp_years.abs().max().max())
                if _anchor and _anchor < 1e6:        # USD miles de millones (USA ~ 4e4)
                    df_gdp_years = df_gdp_years * 1e9
                elif _anchor and _anchor < 1e9:      # USD millones (USA ~ 4e7)
                    df_gdp_years = df_gdp_years * 1e6
                # else: ya esta en USD absolutos -> no se escala

                df_ratio = pd.DataFrame(index=df_target.index, columns=df_target.columns)
                for year in df_target.index.year.unique():
                    if year in df_gdp_years.columns:
                        mask = df_target.index.year == year
                        df_ratio.loc[mask] = df_target.loc[mask].divide(df_gdp_years[year], axis=1) * 100
                df = df_ratio.astype(float)
            except Exception as e:
                st.error(f"Error processing GDP: {e}")

    if iso_mapping:
        df.rename(columns=iso_mapping, inplace=True)
    return df

# ─────────────────────────────────────────────
# CPI: fuente local (Inflation Monitor) con IMF de respaldo
#   Headline: por pais se usa la fuente con el dato mas reciente (empate -> local)
#   y la otra completa los huecos de historia. Core: solo local (IMF no tiene).
#   Si el Inflation Monitor no se puede leer (p.ej. el pipeline semanal lo esta
#   reescribiendo), se cae a IMF sin romper la app.
# ─────────────────────────────────────────────
CPI_LOCAL_SHEETS = {
    "YoY": "YoY_Headline", "MoM": "MoM_SA_Headline", "3m3m": "3M3M_Headline",
    "Core_YoY": "YoY_Core", "Core_MoM": "MoM_SA_Core", "Core_3m3m": "3M3M_Core",
}
CPI_LOCAL_NAME_FIX = {"Dominican Rep.": "Dominican Republic", "UAE": "United Arab Emirates"}

def _read_cpi_sheet(route, sheet):
    src = get_file(route, quiet=True)
    df = pd.read_excel(src, sheet_name=sheet, index_col=0, skiprows=_get_skiprows(src, sheet))
    df.index = pd.to_datetime(df.index, errors="coerce")
    df = df[df.index.notna()].sort_index()
    df.index = df.index.to_period("M").to_timestamp()
    df = df[~df.index.duplicated(keep="last")]
    df.columns = [str(c).strip() for c in df.columns]
    return df.apply(pd.to_numeric, errors="coerce")

@st.cache_data(ttl=3600)
def load_cpi(kind, iso3_mapping):
    """kind: YoY | MoM | 3m3m | Core_YoY | Core_MoM | Core_3m3m. Columnas = nombre de pais."""
    try:
        local = _read_cpi_sheet(INFL_MONITOR_PATH, CPI_LOCAL_SHEETS[kind]).rename(columns=CPI_LOCAL_NAME_FIX)
        local = local.dropna(how="all", axis=1)
    except Exception:
        local = pd.DataFrame()
    if kind.startswith("Core_"):
        return local
    imf_route = os.path.join(DB_BASE_PATH, "IMF/IMF_CPI_Global_iData.xlsx").replace("\\", "/")
    try:
        imf = _read_cpi_sheet(imf_route, kind).rename(columns=iso3_mapping).dropna(how="all", axis=1)
    except Exception:
        imf = pd.DataFrame()
    if local.empty:
        return imf
    if imf.empty:
        return local
    idx = local.index.union(imf.index)
    out = {}
    for c in local.columns.union(imf.columns):
        a = local[c].reindex(idx) if c in local.columns else None
        b = imf[c].reindex(idx) if c in imf.columns else None
        if a is None or b is None:
            out[c] = a if b is None else b
            continue
        la, lb = a.last_valid_index(), b.last_valid_index()
        if lb is not None and (la is None or lb > la):
            a, b = b, a
        out[c] = a.combine_first(b)
    return pd.DataFrame(out, index=idx)

@st.cache_data
def load_real_mpr(mpr_route, cpi_route, iso2_mapping, iso3_mapping, cpi_sheet="YoY"):
    src_mpr = get_file(mpr_route)
    df_mpr = pd.read_excel(src_mpr, sheet_name="Sheet1", index_col=0,
                           skiprows=_get_skiprows(src_mpr, "Sheet1"))
    df_mpr.index = pd.to_datetime(df_mpr.index)
    df_mpr = df_mpr.sort_index()
    df_mpr.columns = [str(c).strip() for c in df_mpr.columns]
    try:
        df_mpr = df_mpr.resample('ME').last()
    except ValueError:
        df_mpr = df_mpr.resample('M').last()
    df_mpr.index = df_mpr.index.to_period('M').to_timestamp()
    if iso2_mapping:
        df_mpr.rename(columns=iso2_mapping, inplace=True)

    df_cpi = load_cpi(cpi_sheet, iso3_mapping)

    common_countries = sorted(
        [c for c in df_mpr.columns if c in df_cpi.columns and str(c) != "nan"],
        key=str.casefold
    )
    if not common_countries:
        return pd.DataFrame()

    df_cpi_aligned = df_cpi[common_countries].reindex(df_mpr.index).ffill(limit=3)
    i  = df_mpr[common_countries] / 100
    pi = df_cpi_aligned / 100
    return ((1 + i) / (1 + pi) - 1) * 100

@st.cache_data
def load_bbg_indicator_raw(route, indicator):
    df_raw = pd.read_excel(get_file(route), sheet_name='Daily_val', header=None)
    code_row      = df_raw.iloc[2]
    indicator_row = df_raw.iloc[4]
    cols = [j for j in range(1, len(indicator_row)) if str(indicator_row[j]).strip() == indicator]
    dates  = pd.to_datetime(df_raw.iloc[6:, 0], errors='coerce')
    values = df_raw.iloc[6:, cols].copy()
    values.columns = [str(code_row[j]).strip() for j in cols]
    values.index = dates
    values = values.loc[values.index.notna()].sort_index()
    values = values.apply(pd.to_numeric, errors='coerce')
    values = values[[c for c in values.columns if c.lower() != 'nan']]
    return values

@st.cache_data
def load_yahoo_fx_raw(route):
    """Lee la hoja FX de Yahoo_Prices.xlsx.
    Estructura: 6 filas de header (Description/Source/Unit/Frequency/SA/ISO3), datos desde fila 7."""
    df_raw  = pd.read_excel(get_file(route), sheet_name="FX", header=None)
    iso_row = df_raw.iloc[5]                          # fila 6 = ISO3
    dates   = pd.to_datetime(df_raw.iloc[6:, 0], errors="coerce")
    values  = df_raw.iloc[6:, 1:].copy()
    values.columns = [str(iso_row.iloc[j]).strip() for j in range(1, len(iso_row))]
    values.index   = dates
    values = values.loc[values.index.notna()].sort_index()
    values = values.apply(pd.to_numeric, errors="coerce")
    values = values[[c for c in values.columns if c not in ("nan", "ISO3", "Description")]]
    return values

@st.cache_data
def load_yahoo_msci_raw(route):
    """Lee la hoja MSCI de Yahoo_Prices.xlsx (misma estructura que FX: 6 filas header, ISO3 en fila 6)."""
    df_raw  = pd.read_excel(get_file(route), sheet_name="MSCI", header=None)
    iso_row = df_raw.iloc[5]
    dates   = pd.to_datetime(df_raw.iloc[6:, 0], errors="coerce")
    values  = df_raw.iloc[6:, 1:].copy()
    values.columns = [str(iso_row.iloc[j]).strip() for j in range(1, len(iso_row))]
    values.index   = dates
    values = values.loc[values.index.notna()].sort_index()
    values = values.apply(pd.to_numeric, errors="coerce")
    values = values[[c for c in values.columns if c not in ("nan", "ISO3", "Description")]]
    return values

@st.cache_data
def load_yahoo_agg_raw(route, sheet="MSCI_Agg"):
    """Lee una hoja de agregados de Yahoo_Prices (misma estructura que FX/MSCI: 6 filas
    de header y el codigo en la fila 6, pero los codigos son indices — EM, ACWI, LATAM —
    en lugar de ISO3). Se usa como benchmark de las filas relativas."""
    df_raw  = pd.read_excel(get_file(route), sheet_name=sheet, header=None)
    code_row = df_raw.iloc[5]
    dates   = pd.to_datetime(df_raw.iloc[6:, 0], errors="coerce")
    values  = df_raw.iloc[6:, 1:].copy()
    values.columns = [str(code_row.iloc[j]).strip() for j in range(1, len(code_row))]
    values.index   = dates
    values = values.loc[values.index.notna()].sort_index()
    values = values.apply(pd.to_numeric, errors="coerce")
    return values[[c for c in values.columns if c not in ("nan", "ISO3", "Description")]]

def transform_bbg_fx(df_raw, iso_mapping, calc_type):
    values = df_raw.copy()
    if calc_type in ('fx_mom', 'fx_yoy'):
        try:
            df_monthly = values.resample('ME').last()
        except ValueError:
            df_monthly = values.resample('M').last()
        df_monthly.index = df_monthly.index.to_period('M').to_timestamp()
        values = df_monthly.pct_change(1) * 100 if calc_type == 'fx_mom' else df_monthly.pct_change(12) * 100
    if iso_mapping:
        values = values.rename(columns=iso_mapping)
    return values

@st.cache_data
def load_citi_tot(route):
    """Lee el archivo Citi TOT (sheet Data): fechas como índice, columnas ISO3. Devuelve datos diarios."""
    df = pd.read_excel(get_file(route), sheet_name="Data", index_col=0, parse_dates=True, engine="openpyxl")
    df = df.sort_index()
    df.columns = [str(c).strip() for c in df.columns]
    df = df.apply(pd.to_numeric, errors="coerce")
    return df

@st.cache_data
def load_citi_cds(route, sheet="5Y"):
    """Lee CDS.xlsx (Citi Velocity). Estructura: fila 1 = ISO3, fila 2 = codigo de
    instrumento, datos desde fila 3 con la fecha en la col A (mas reciente arriba).
    Devuelve datos diarios indexados por fecha, columnas = ISO3 (aun sin traducir)."""
    df_raw = pd.read_excel(get_file(route), sheet_name=sheet, header=None)
    iso_row  = df_raw.iloc[0]                 # fila 1 = ISO3
    date_col = df_raw.iloc[2:, 0]             # fila 3+ = fechas
    if pd.api.types.is_numeric_dtype(date_col):
        dates = pd.to_datetime(date_col, unit="D", origin="1899-12-30", errors="coerce")
    else:
        dates = pd.to_datetime(date_col, errors="coerce")
    values = df_raw.iloc[2:, 1:].copy()
    values.columns = [str(iso_row.iloc[j]).strip() for j in range(1, len(iso_row))]
    values.index = dates
    values = values.loc[values.index.notna()].sort_index()
    values = values.apply(pd.to_numeric, errors="coerce")
    values = values[[c for c in values.columns if c not in ("nan", "ISO", "")]]
    return values

@st.cache_data
def load_embi(route, sheet="SPREAD_WORST_DURTN_WEIGHTED", iso_mapping=None):
    """Lee EMBI Div.xlsx (JPM EMBIG Diversified via Bloomberg). Estructura: fila 1 = ISO3
    (vacio en los agregados), fila 2 = nombre del indice/pais, fila 3 = "Date" + ticker,
    datos desde fila 4 con la fecha en la col A (ascendente).
    Devuelve datos diarios indexados por fecha, columnas = nombre de pais. Si hay fila
    ISO3 y se pasa iso_mapping, el nombre sale del ISO_Master_Table (asi coincide con el
    resto de las bases). Los agregados se renombran a EMBI / IG / HY para mantener los
    codigos que usa el dashboard, y se descartan luego por no ser paises."""
    df_raw = pd.read_excel(get_file(route), sheet_name=sheet, header=None)
    # Los nombres de pais estan en la fila inmediatamente arriba de la fila "Date".
    # Robusto al layout viejo (nombres fila 1, Date fila 2) y al nuevo (ISO3 fila 1,
    # nombres fila 2, Date fila 3) tras agregar la fila de ISO3.
    _col_a = df_raw.iloc[:, 0].astype(str).str.strip().str.lower()
    _date_hdr = _col_a[_col_a == "date"].index
    _name_idx = (_date_hdr[0] - 1) if len(_date_hdr) else 0
    name_row = df_raw.iloc[_name_idx]          # fila de nombres de pais
    date_col = df_raw.iloc[2:, 0]             # fila 3+ = fechas (la fila "Date" cae como NaT y se filtra)
    if pd.api.types.is_numeric_dtype(date_col):
        dates = pd.to_datetime(date_col, unit="D", origin="1899-12-30", errors="coerce")
    else:
        dates = pd.to_datetime(date_col, errors="coerce")
    _fix = {"Cote D'Ivoire": "Ivory Coast", "Cote D'ivoire": "Ivory Coast",
            "EMBIG Div": "EMBI", "High Grade": "IG", "High Yield": "HY"}
    _iso_row = df_raw.iloc[0] if _col_a.iloc[0] == "iso3" and _name_idx > 0 else None
    _cols = []
    for j in range(1, len(name_row)):
        nm = str(name_row.iloc[j]).strip()
        iso = str(_iso_row.iloc[j]).strip() if _iso_row is not None else ""
        if iso_mapping and iso in iso_mapping:
            _cols.append(iso_mapping[iso])
        else:
            _cols.append(_fix.get(nm, nm))
    values = df_raw.iloc[2:, 1:].copy()
    values.columns = _cols
    values.index = dates
    values = values.loc[values.index.notna()].sort_index()
    values = values.apply(pd.to_numeric, errors="coerce")
    # El archivo trae nombres duplicados = dos "vintages" (uno viejo que dejo de
    # actualizarse, otro al dia). Nos quedamos con la columna cuya ultima fecha con
    # dato es la mas reciente (robusto al orden de columnas).
    if values.columns.duplicated().any():
        best = {}
        for i, col in enumerate(values.columns):
            lv = values.iloc[:, i].last_valid_index()
            if col not in best or (lv is not None and (best[col][1] is None or lv > best[col][1])):
                best[col] = (i, lv)
        values = values.iloc[:, sorted(pos for pos, _ in best.values())]
    values = values[[c for c in values.columns if c not in ("nan", "")]]
    return values

@st.cache_data
def load_em_spreads(route, iso_mapping):
    df_raw = pd.read_excel(get_file(route), sheet_name='data', header=None)
    codes  = [str(c).strip() for c in df_raw.iloc[3, 1:].tolist()]
    dates  = pd.to_datetime(df_raw.iloc[4:, 0], errors='coerce')
    values = df_raw.iloc[4:, 1:].copy()
    values.columns = codes
    values.index = dates
    values = values.loc[values.index.notna()].sort_index()
    values = values.apply(pd.to_numeric, errors='coerce')

    if iso_mapping:
        values.rename(columns=iso_mapping, inplace=True)
    return values

@st.cache_data(ttl=0)
def load_it_targets(it_route):
    """Returns DataFrame indexed by ISO3 with columns: Centro, Piso, Techo, Tipo (all in %)."""
    df_it = pd.read_excel(get_file(it_route), sheet_name="IT")
    df_it.columns = [str(c).strip() for c in df_it.columns]
    # Use positional columns: 0=ISO3, 2=Centro, 3=Piso, 4=Techo, 5=Tipo
    df_it = df_it.iloc[:, [0, 2, 3, 4, 5]].copy()
    df_it.columns = ["ISO3", "Centro", "Piso", "Techo", "Tipo"]
    df_it["ISO3"] = df_it["ISO3"].astype(str).str.strip()
    df_it = df_it[df_it["ISO3"].notna() & (df_it["ISO3"] != "nan") & (df_it["ISO3"] != "")]
    df_it = df_it.set_index("ISO3")
    for col in ["Centro", "Piso", "Techo"]:
        df_it[col] = pd.to_numeric(df_it[col], errors="coerce") * 100  # to %
    return df_it

@st.cache_data(ttl=0)
def load_it_deviation(cpi_route, it_route, iso3_mapping, cpi_sheet="YoY"):
    """Returns DataFrame of (CPI - IT center) for all IT countries."""
    df_targets = load_it_targets(it_route)
    df_cpi = load_cpi(cpi_sheet, iso3_mapping)
    result = pd.DataFrame(index=df_cpi.index)
    for iso3, row in df_targets.iterrows():
        country_name = iso3_mapping.get(iso3)
        if country_name and country_name in df_cpi.columns and pd.notna(row["Centro"]):
            result[country_name] = df_cpi[country_name] - row["Centro"]
    return result

def load_df_for_metric(db_key, metric_key):
    db_cfg     = DATABASES[db_key]
    file_route = os.path.join(DB_BASE_PATH, db_cfg["file"]).replace("\\", "/")
    iso_format = db_cfg["iso_format"]
    loader     = db_cfg.get("loader", "default")
    m_cfg      = db_cfg["metrics"][metric_key]
    metric_loader = m_cfg.get("loader", loader)

    try:
        if loader == "yahoo_fx":
            return transform_bbg_fx(load_yahoo_fx_raw(file_route), iso_dicts[iso_format], m_cfg["calc"])
        if loader == "yahoo_msci":
            return transform_bbg_fx(load_yahoo_msci_raw(file_route), iso_dicts[iso_format], m_cfg["calc"])
        if loader == "bbg_fx":
            return transform_bbg_fx(load_bbg_indicator_raw(file_route, "FX"), iso_dicts[iso_format], m_cfg["calc"])
        if loader == "bbg_lc10y":
            return load_bbg_indicator_raw(file_route, "LC10y").rename(columns=iso_dicts[iso_format])
        if loader == "bbg_ndf":
            df_ndf = load_bbg_indicator_raw(file_route, "NDF")
            _yahoo_fx_path = os.path.join(DB_BASE_PATH, "Yahoo", "Yahoo_Prices.xlsx").replace("\\", "/")
            df_fx  = load_yahoo_fx_raw(_yahoo_fx_path)
            common = [c for c in df_ndf.columns if c in df_fx.columns]
            df = ((df_ndf[common] / df_fx[common].reindex(df_ndf.index, method="ffill")) - 1) * 100
            return df.rename(columns=iso_dicts[iso_format])
        if loader == "em_spreads":
            return load_em_spreads(file_route, iso_dicts[iso_format])
        if loader == "citi_cds":
            df_cds = load_citi_cds(file_route, m_cfg["sheet"])
            if iso_dicts[iso_format]:
                df_cds = df_cds.rename(columns=iso_dicts[iso_format])
            return df_cds
        if loader == "embi":
            return load_embi(file_route, m_cfg["sheet"], iso_dicts["ISO3"])
        if loader == "citi_tot":
            df_citi = load_citi_tot(file_route)
            if iso_dicts[iso_format]:
                df_citi = df_citi.rename(columns=iso_dicts[iso_format])
            if m_cfg["calc"] == "yoy_monthly":
                try:
                    df_citi = df_citi.resample("ME").last()
                except ValueError:
                    df_citi = df_citi.resample("M").last()
                df_citi.index = df_citi.index.to_period("M").to_timestamp()
                return df_citi.pct_change(12) * 100
            return df_citi
        if metric_loader == "cpi":
            return load_cpi(m_cfg["sheet"], iso_dicts["ISO3"])
        if metric_loader == "it_deviation":
            return load_it_deviation(file_route, IT_POLITICS_PATH, iso_dicts["ISO3"])
        if metric_loader == "it_deviation_3m3m":
            return load_it_deviation(file_route, IT_POLITICS_PATH, iso_dicts["ISO3"], cpi_sheet="3m3m")
        if m_cfg["calc"] == "real_mpr":
            cpi_route = os.path.join(DB_BASE_PATH, "IMF/IMF_CPI_Global_iData.xlsx").replace("\\", "/")
            return load_real_mpr(file_route, cpi_route, iso_dicts["ISO2"], iso_dicts["ISO3"])
        if m_cfg["calc"] == "real_mpr_3m3m":
            cpi_route = os.path.join(DB_BASE_PATH, "IMF/IMF_CPI_Global_iData.xlsx").replace("\\", "/")
            return load_real_mpr(file_route, cpi_route, iso_dicts["ISO2"], iso_dicts["ISO3"], cpi_sheet="3m3m")
        return load_and_transform_data(
            file_route, m_cfg["sheet"], iso_dicts[iso_format],
            iso_format, m_cfg.get("calc"), MACRO_MONITOR_PATH,
            m_cfg.get("drop_projections", False)
        )
    except Exception as e:
        return pd.DataFrame()


@st.cache_data
def load_tradeable_groups(bbg_route, em_spreads_route, iso2_map, iso3_map):
    """Build data-driven country groups from BBG and EM Spreads datasets."""
    def _map(codes, iso_map):
        out = set()
        for c in codes:
            name = iso_map.get(str(c).strip())
            if name and str(name) != "nan":
                out.add(name)
        return sorted(out, key=str.casefold)

    groups = {}
    try:
        # "Has FX Data" — desde Yahoo FX (ISO3 en fila 6)
        yahoo_path = os.path.join(DB_BASE_PATH, "Yahoo", "Yahoo_Prices.xlsx")
        hdr_y   = pd.read_excel(yahoo_path, sheet_name="FX", header=None, nrows=6)
        iso_row = hdr_y.iloc[5]
        codes   = [str(iso_row.iloc[j]).strip() for j in range(1, len(iso_row))
                   if str(iso_row.iloc[j]).strip() not in ("nan", "ISO3", "")]
        groups["Has FX Data"] = _map(codes, iso3_map)

        hdr_m   = pd.read_excel(yahoo_path, sheet_name="MSCI", header=None, nrows=6)
        iso_m   = hdr_m.iloc[5]
        codes_m = [str(iso_m.iloc[j]).strip() for j in range(1, len(iso_m))
                   if str(iso_m.iloc[j]).strip() not in ("nan", "ISO3", "")]
        groups["Has MSCI Data"] = _map(codes_m, iso3_map)
    except Exception:
        pass
    try:
        # NDF y LC Yield siguen en BBG
        src = get_file(bbg_route)
        hdr = pd.read_excel(src, sheet_name="Daily_val", header=None, nrows=6)
        code_row = hdr.iloc[2]
        ind_row  = hdr.iloc[4]
        for ind, group_name in [
            ("NDF",   "Has NDF Data"),
            ("LC10y", "Has LC Yield"),
        ]:
            cols  = [j for j in range(1, len(ind_row)) if str(ind_row[j]).strip() == ind]
            codes = [str(code_row[j]).strip() for j in cols]
            groups[group_name] = _map(codes, iso3_map)
    except Exception:
        pass

    try:
        src = get_file(em_spreads_route)
        hdr = pd.read_excel(src, sheet_name="data", header=None, nrows=4)
        codes = [str(c).strip() for c in hdr.iloc[3, 1:].tolist()]
        groups["Has EM Spread"] = _map(codes, iso2_map)
    except Exception:
        pass

    if groups:
        groups["Any Tradeable"] = sorted(
            set().union(*groups.values()), key=str.casefold
        )
    return groups


@st.cache_data
def load_rating_groups(ratings_route, iso3_map):
    """Group ISO3 countries by average rating (S&P/Moody's/Fitch) from ratings_monitor.xlsx (hoja Monitor)."""
    try:
        src = get_file(ratings_route)
        df = pd.read_excel(src, sheet_name="Monitor", usecols=["ISO3", "Rating promedio"])
        df.columns = ["ISO3", "Rating"]
        df = df[df["ISO3"].notna() & df["Rating"].notna()].copy()
        df["ISO3"]   = df["ISO3"].astype(str).str.strip()
        df["Rating"] = df["Rating"].astype(str).str.strip()
        # Keep only valid 3-letter ISO3 codes (skip city-level entries like "AbuDh")
        df = df[df["ISO3"].str.match(r"^[A-Z]{3}$")]
        groups = {}
        for rating, grp in df.groupby("Rating"):
            codes = [c for c in grp["ISO3"].tolist() if c in iso3_map]
            if codes:
                groups[str(rating)] = codes
        return groups
    except Exception:
        return {}


@st.cache_data
def load_fx_regime_stats(yahoo_route, years):
    """Estadisticos de regimen cambiario por ISO3 a partir de la hoja FX.

    Devuelve un DataFrame indexado por ISO3 con anchor / vol / two_way / still /
    drift. Ver el bloque FX_REGIME_DEFAULTS para que mide cada uno y por que.
    """
    try:
        daily = load_yahoo_fx_raw(yahoo_route)
    except Exception:
        return pd.DataFrame()
    if daily.empty:
        return pd.DataFrame()

    end   = daily.index.max()
    start = end - pd.DateOffset(years=int(years))
    win   = daily.loc[start:end]

    # Mediana mensual: inmune a los ticks sueltos de Yahoo, que en varias
    # monedas pegadas (QAT, MAR, BHR) son la mitad de la varianza diaria.
    try:
        monthly = win.resample("ME").median()
    except ValueError:
        monthly = win.resample("M").median()
    lr = np.log(monthly.where(monthly > 0)).diff()

    eur = lr["EMU"] if "EMU" in lr.columns else None
    rows = {}
    for c in win.columns:
        if c in ("DXY", "XDR", "EMU"):
            continue
        s_usd = lr[c].dropna()
        if len(s_usd) < FX_REGIME_MIN_OBS:
            continue
        alive = win[c].dropna()
        if alive.empty or (end - alive.index.max()).days > 60:
            continue          # serie discontinuada: no clasificar

        vol_usd = s_usd.std() * np.sqrt(12) * 100
        anchor_name, vol, s = "USD", vol_usd, s_usd
        if eur is not None:
            s_eur   = (lr[c] - eur).dropna()
            vol_eur = s_eur.std() * np.sqrt(12) * 100
            if vol_eur < vol_usd and vol_eur < FX_REGIME_DEFAULTS["peg_vol"]:
                anchor_name, vol, s = "EUR", vol_eur, s_eur

        d = np.log(alive.where(alive > 0)).diff().dropna()
        rows[c] = {
            "anchor":  anchor_name,
            "vol":     vol,
            "two_way": min((s < -0.001).mean(), (s > 0.001).mean()) * 100,
            "still":   (d.abs() < 0.0005).mean() * 100,
            "drift":   s_usd.mean() * 12 * 100,
        }
    return pd.DataFrame(rows).T if rows else pd.DataFrame()


def classify_fx_regime(stats, float_vol, peg_vol, still_peg, two_way):
    """Reparte los ISO3 de `stats` en los cuatro regimenes. El orden importa:
    peg primero (una tablita puede tener vol alta por un salto discreto), crawl
    despues (vol alta pero en una sola direccion), y recien ahi el corte de vol."""
    groups = {k: [] for k in FX_REGIME_ORDER}
    if stats is None or stats.empty:
        return groups
    for code, r in stats.iterrows():
        if r["still"] >= still_peg or r["vol"] < peg_vol:
            label = "Pegged"
        elif r["two_way"] < two_way:
            label = "Crawl / Step-deval"
        elif r["vol"] >= float_vol:
            label = "Floaters"
        else:
            label = "Managed"
        groups[label].append(str(code))
    return groups


def fx_regime_settings():
    """Umbrales vigentes, tomados de session_state para que los controles del
    sidebar (que se dibujan mas abajo) reconfiguren los grupos en el proximo rerun.
    Siembra los defaults aca para que los widgets se creen solo con `key`.

    Todo valor se sanea antes de salir. Si un umbral roto llega al calculo, los
    cuatro grupos quedan vacios, la categoria FX Regime desaparece del selector
    y el panel se vuelve inalcanzable: el usuario pierde la unica via para
    deshacer lo que acaba de tocar. Dos formas de romperlo, las dos reales:
    vaciar una caja (number_input devuelve None) y pedir una ventana de 1 anio,
    que deja 12 retornos mensuales contra los FX_REGIME_MIN_OBS que exige la
    estimacion y se queda sin un solo pais.

    Se llama una sola vez por rerun y antes de que existan los widgets, que es
    la unica ventana donde se puede escribir un key ligado a un widget. Por eso
    devuelve el valor saneado Y lo escribe de vuelta: si solo lo devolviera, la
    caja seguiria mostrando el valor roto mientras el calculo usa otro."""
    out = {}
    for k, v in FX_REGIME_DEFAULTS.items():
        key = f"fxreg_{k}"
        st.session_state.setdefault(key, v)
        cur = st.session_state[key]
        out[k] = v if cur is None else cur
    try:
        out["years"] = max(FX_REGIME_MIN_YEARS, int(out["years"]))
    except (TypeError, ValueError):
        out["years"] = FX_REGIME_DEFAULTS["years"]
    for k, val in out.items():
        st.session_state[f"fxreg_{k}"] = val
    return out


def fx_regime_note():
    """Si la categoria no llego a armarse, decirlo. Antes fallaba en silencio: la
    categoria simplemente no aparecia en el selector y no habia forma de saber
    por que."""
    if FX_REGIME_ERROR and not GROUP_CATEGORIES.get("FX Regime"):
        st.sidebar.caption(f"💱 FX Regime no disponible — {FX_REGIME_ERROR}")


def _reset_fx_regime():
    for k, v in FX_REGIME_DEFAULTS.items():
        st.session_state[f"fxreg_{k}"] = v


def render_fx_regime_panel(iso3_map):
    """Panel del sidebar con la definicion de floater, sus umbrales y el detalle
    pais por pais. Se dibuja una sola vez por rerun (las vistas son excluyentes)."""
    with st.sidebar.expander("💱 FX Regime — definicion", expanded=False):
        st.caption(
            "Clasificacion ad hoc a partir de la hoja FX de Yahoo_Prices, sin lista "
            "oficial de por medio. Sobre una ventana movil se miden tres cosas: la "
            "**vol** anualizada de las variaciones mensuales (nivel mensual = mediana "
            "del mes, para no comerse los ticks malos de Yahoo), el **two-way** "
            "— el menor de los dos porcentajes, meses que aprecia vs meses que "
            "deprecia — y el **still**, el porcentaje de dias que el precio no se "
            "mueve. La vol se mide contra el USD salvo que la moneda se mueva mucho "
            "menos contra el EUR (DNK, SRB, ROU)."
        )
        st.caption(
            "**Pegged**: still alto o vol por debajo del piso. · "
            "**Crawl / Step-deval**: se mueve, pero casi siempre para el mismo lado "
            "(TUR, ARG, VEN, BOL). · **Floaters**: vol arriba del corte y dos vias. · "
            "**Managed**: el resto."
        )
        c1, c2 = st.columns(2)
        c1.number_input("Ventana (años)", min_value=FX_REGIME_MIN_YEARS, max_value=20,
                        step=1, key="fxreg_years")
        c2.number_input("Vol piso floater (%)", min_value=0.5, max_value=30.0, step=0.5,
                        key="fxreg_float_vol")
        c3, c4 = st.columns(2)
        c3.number_input("Vol techo peg (%)", min_value=0.0, max_value=10.0, step=0.5,
                        key="fxreg_peg_vol")
        c4.number_input("Two-way min (%)", min_value=0.0, max_value=50.0, step=1.0,
                        key="fxreg_two_way")
        st.number_input("Dias sin cambio p/ peg (%)", min_value=10.0, max_value=100.0, step=5.0,
                        key="fxreg_still_peg")
        # on_click y no un if: el callback corre antes del rerun, que es la unica
        # ventana donde Streamlit deja reescribir un key ya ligado a un widget.
        st.button("Restaurar defaults", key="fxreg_reset", on_click=_reset_fx_regime)

        if FX_REGIME_STATS is not None and not FX_REGIME_STATS.empty:
            _cfg = FX_REGIME_SETTINGS
            _grp = classify_fx_regime(FX_REGIME_STATS, _cfg["float_vol"], _cfg["peg_vol"],
                                      _cfg["still_peg"], _cfg["two_way"])
            regime_of = {c: g for g, codes in _grp.items() for c in codes}
            tbl = FX_REGIME_STATS.copy()
            tbl["Regime"]  = [regime_of.get(i, "") for i in tbl.index]
            tbl["Country"] = [iso3_map.get(i, i) for i in tbl.index]
            tbl = tbl.rename(columns={"anchor": "Anchor", "vol": "Vol %",
                                      "two_way": "Two-way %", "still": "Still %",
                                      "drift": "Drift %"})
            tbl = tbl[["Country", "Regime", "Anchor", "Vol %", "Two-way %", "Still %", "Drift %"]]
            tbl = tbl.sort_values(["Regime", "Vol %"], ascending=[True, False])
            st.dataframe(tbl.round(1), use_container_width=True, hide_index=True, height=300)
        else:
            st.info("Sin datos de FX para clasificar.")


# 5. MAIN APP LOGIC
iso_dicts = load_iso_mapping(ISO_PATH)

try:
    _bbg_r = os.path.join(DB_BASE_PATH, "BBG/BBG_withformulas.xlsm").replace("\\", "/")
    _spr_r = os.path.join(DB_BASE_PATH, "BBG/em_spreads_10Y.xlsx").replace("\\", "/")
    COUNTRY_GROUPS.update(load_tradeable_groups(_bbg_r, _spr_r, iso_dicts["ISO2"], iso_dicts["ISO3"]))
except Exception:
    pass

try:
    _rating_groups = load_rating_groups(RATINGS_PATH, iso_dicts["ISO3"])
    COUNTRY_GROUPS.update(_rating_groups)
    GROUP_CATEGORIES["Credit Rating"] = [r for r in RATING_ORDER if r in _rating_groups]
except Exception:
    pass

FX_REGIME_STATS = pd.DataFrame()
FX_REGIME_ERROR = ""
FX_REGIME_SETTINGS = dict(FX_REGIME_DEFAULTS)
try:
    _yahoo_r = os.path.join(DB_BASE_PATH, "Yahoo", "Yahoo_Prices.xlsx").replace("\\", "/")
    _fx_set  = fx_regime_settings()
    FX_REGIME_SETTINGS = _fx_set
    FX_REGIME_STATS = load_fx_regime_stats(_yahoo_r, _fx_set["years"])
    _fx_groups = classify_fx_regime(
        FX_REGIME_STATS, _fx_set["float_vol"], _fx_set["peg_vol"],
        _fx_set["still_peg"], _fx_set["two_way"],
    )
    _fx_groups = {k: v for k, v in _fx_groups.items() if v}
    COUNTRY_GROUPS.update(_fx_groups)
    GROUP_CATEGORIES["FX Regime"] = [g for g in FX_REGIME_ORDER if g in _fx_groups]
    if not _fx_groups:
        FX_REGIME_ERROR = "la hoja FX no dejo ningun pais clasificable"
except Exception as _e:
    FX_REGIME_ERROR = str(_e)

try:
    if USE_DROPBOX_API:
        st.sidebar.image(get_file(LOGO_PATH, quiet=True), use_container_width=True)
    elif os.path.exists(LOGO_PATH):
        st.sidebar.image(LOGO_PATH, use_container_width=True)
except Exception:
    pass

st.sidebar.divider()
view_mode = st.sidebar.radio("", ["📊 Variable View", "🌍 Country View", "📐 Valuation",
                                  "📉 EMBI Pairs",
                                  "🔀 Cross Variable", "🎯 IT Tracker"],
                             horizontal=True, label_visibility="collapsed")
st.sidebar.divider()
if st.sidebar.button("🔄 Refresh Data"):
    st.cache_data.clear()
    st.rerun()

# ── COUNTRY VIEW ──────────────────────────────────────────────────────────────
if view_mode == "🌍 Country View":
    all_country_names = sorted(
        {n for n in list(iso_dicts["ISO3"].values()) + list(iso_dicts["ISO2"].values()) if str(n) != "nan"},
        key=str.casefold
    )
    selected_country = st.sidebar.selectbox("🌍 Select Country:", all_country_names)

    st.markdown(f"## {selected_country}")
    st.caption("Latest available data · sparklines show last 5 years")
    st.divider()

    prev_cat  = None

    for cat, label, db_key, metric_key, fmt in COUNTRY_VIEW_METRICS:
        if cat != prev_cat:
            if prev_cat is not None:
                st.markdown("<hr style='margin:4px 0; border-color:#333;'>", unsafe_allow_html=True)
            st.markdown(
                f"<div style='color:#6BBC88; font-weight:600; font-size:0.82em; "
                f"letter-spacing:0.08em; margin:6px 0 2px 0;'>{cat.upper()}</div>",
                unsafe_allow_html=True
            )
            prev_cat = cat

        col_metric, col_val, col_date, col_spark = st.columns([2.5, 0.8, 1.0, 2.5])
        df_m = load_df_for_metric(db_key, metric_key)

        if df_m.empty or selected_country not in df_m.columns:
            col_metric.write(label)
            col_val.write("—")
            col_date.write("—")
            continue

        series = df_m[selected_country].dropna()
        if series.empty:
            col_metric.write(label)
            col_val.write("—")
            col_date.write("—")
            continue

        last_val  = series.iloc[-1]
        last_date = series.index[-1]
        date_str  = _fmt_period(last_date, series.index)

        col_metric.write(label)
        col_val.write(f"{last_val:{fmt}}")
        col_date.write(date_str)

        cutoff = last_date - pd.DateOffset(years=4)
        spark = series[series.index >= cutoff]
        if not spark.empty:
            fig_s = go.Figure(go.Scatter(
                x=spark.index, y=spark.values, mode="lines",
                line=dict(color="#6BBC88", width=1.5),
            ))
            fig_s.update_layout(
                margin=dict(l=0, r=0, t=2, b=2), height=55,
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                xaxis=dict(visible=False), yaxis=dict(visible=False),
                showlegend=False,
                shapes=[dict(
                    type="line", xref="paper", yref="y",
                    x0=0, x1=1, y0=0, y1=0,
                    line=dict(color="rgba(255,255,255,0.35)", width=1)
                )],
            )
            col_spark.plotly_chart(fig_s, use_container_width=True,
                                   config={"displayModeBar": False},
                                   key=f"spark_{db_key}_{metric_key}")

    st.stop()

# ── EMBI PAIRS VIEW ───────────────────────────────────────────────────────────
if view_mode == "📉 EMBI Pairs":
    df_embi = load_df_for_metric("EMBI (JPM)", "EMBI Spread (bps)")
    if df_embi.empty:
        st.error("No se pudo cargar EMBI Div.xlsx.")
        st.stop()

    # El EMBI viene con columnas = nombre de pais y el selector es por ISO3, asi que se
    # arma el mapa inverso. Los agregados (EMBI, HY, IG) no tienen ISO3 y quedan con su
    # propio nombre como codigo: comparar un pais contra el indice global es justamente
    # uno de los usos de esta vista, no se descartan.
    _name2iso = {v: k for k, v in iso_dicts["ISO3"].items() if str(v) != "nan"}
    _embi_opts = {}
    for _col in df_embi.columns:
        if df_embi[_col].dropna().empty:
            continue
        _embi_opts[_name2iso.get(_col, str(_col).strip().upper())] = _col
    _embi_codes = sorted(_embi_opts, key=str.casefold)

    def _embi_lbl(code):
        name = str(_embi_opts[code]).strip()
        return code if name.upper() == code else f"{code} — {name}"

    def _embi_idx(code, fallback):
        return _embi_codes.index(code) if code in _embi_codes else fallback

    st.sidebar.header("⚙️ Settings")
    code_a = st.sidebar.selectbox("🅰 Country A:", _embi_codes, index=_embi_idx("ARG", 0),
                                  format_func=_embi_lbl, key="embi_a")
    code_b = st.sidebar.selectbox("🅱 Country B:", _embi_codes,
                                  index=_embi_idx("BRA", min(1, len(_embi_codes) - 1)),
                                  format_func=_embi_lbl, key="embi_b")
    embi_period = st.sidebar.radio("Period:", ["1Y", "3Y", "5Y", "10Y", "Max", "Custom"],
                                   index=2, horizontal=True, key="embi_period")
    embi_bins = st.sidebar.slider("Histogram bins:", 20, 100, 50, 5, key="embi_bins")

    if code_a == code_b:
        st.warning("Elegi dos series distintas.")
        st.stop()

    name_a, name_b = _embi_opts[code_a], _embi_opts[code_b]
    pair = df_embi[[name_a, name_b]].dropna(how="all")
    d_first, d_last = pair.index.min(), pair.index.max()

    if embi_period == "Custom":
        _c1, _c2 = st.sidebar.columns(2)
        _def0 = max(d_first, d_last - pd.DateOffset(years=5))
        d0 = pd.Timestamp(_c1.date_input("From:", value=_def0.date(), min_value=d_first.date(),
                                         max_value=d_last.date(), key="embi_d0"))
        d1 = pd.Timestamp(_c2.date_input("To:", value=d_last.date(), min_value=d_first.date(),
                                         max_value=d_last.date(), key="embi_d1"))
    elif embi_period == "Max":
        d0, d1 = d_first, d_last
    else:
        d0, d1 = d_last - pd.DateOffset(years=int(embi_period[:-1])), d_last

    sub = pair.loc[d0:d1]
    a_ser, b_ser = sub[name_a].dropna(), sub[name_b].dropna()
    # El spread se calcula solo sobre los dias que tienen dato en las dos series: si se
    # rellenara, los feriados de un pais inventarian movimientos del diferencial.
    sp = (sub[name_a] - sub[name_b]).dropna()
    if a_ser.empty or b_ser.empty or sp.empty:
        st.warning("No hay dias con dato para las dos series en el rango elegido.")
        st.stop()

    C_A_, C_B_ = "#6BBC88", "#F5A623"      # serie A / serie B
    C_SP_, C_NOW_ = "#6BBC88", "#ED483F"   # spread / valor actual
    C_BAR_ = "#467886"                     # barras del histograma
    C_REF_ = "rgba(255,255,255,0.45)"      # lineas de referencia

    sp_last, sp_mean, sp_med = sp.iloc[-1], sp.mean(), sp.median()
    sp_p10, sp_p90 = sp.quantile(0.10), sp.quantile(0.90)
    sp_pct = float((sp <= sp_last).mean() * 100)
    lectura = ("comprimido — CARO vs. su historia" if sp_pct <= 25 else
               "amplio — BARATO vs. su historia" if sp_pct >= 75 else
               "en linea con su historia")

    st.markdown(f"## EMBI: {name_a} vs {name_b}")
    st.caption(f"{sp.index[0]:%d %b %Y} – {sp.index[-1]:%d %b %Y} · {len(sp):,} dias con dato "
               f"en ambas series · el spread es {code_a} − {code_b} en bps")

    _m1, _m2, _m3, _m4 = st.columns(4)
    _m1.metric(f"{code_a}", f"{a_ser.iloc[-1]:,.0f} bps",
               f"{a_ser.iloc[-1] - a_ser.iloc[0]:+,.0f} vs inicio", delta_color="inverse")
    _m2.metric(f"{code_b}", f"{b_ser.iloc[-1]:,.0f} bps",
               f"{b_ser.iloc[-1] - b_ser.iloc[0]:+,.0f} vs inicio", delta_color="inverse")
    _m3.metric(f"Spread {code_a} − {code_b}", f"{sp_last:,.0f} bps",
               f"{sp_last - sp.iloc[0]:+,.0f} vs inicio", delta_color="inverse")
    _m4.metric("Percentil del spread", f"{sp_pct:.0f}", lectura, delta_color="off")

    # 1. Niveles
    fig_lv = go.Figure()
    for _s, _c, _code, _name in ((a_ser, C_A_, code_a, name_a), (b_ser, C_B_, code_b, name_b)):
        fig_lv.add_trace(go.Scatter(x=_s.index, y=_s.values, mode="lines",
                                    name=f"{_code} · {_name}", line=dict(color=_c, width=2),
                                    hovertemplate=f"{_code}: %{{y:,.0f}} bps<extra></extra>"))
        fig_lv.add_annotation(x=_s.index[-1], y=_s.iloc[-1], text=f"<b>{_code} {_s.iloc[-1]:,.0f}</b>",
                              showarrow=False, xanchor="left", xshift=8, font=dict(color=_c, size=13))
    fig_lv.update_layout(xaxis_title="", yaxis_title="bps", hovermode="x unified",
                         legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title=""),
                         margin=dict(r=90))
    fig_lv.update_yaxes(gridcolor="rgba(255,255,255,0.1)")
    st.markdown("#### 1 · Evolucion de ambos EMBI")
    st.plotly_chart(fig_lv, use_container_width=True, key="embi_levels")

    # 2. Spread
    fig_sp = go.Figure(go.Scatter(x=sp.index, y=sp.values, mode="lines",
                                  line=dict(color=C_SP_, width=2), name="Spread",
                                  hovertemplate="%{y:,.0f} bps<extra></extra>"))
    fig_sp.add_hline(y=sp_mean, line=dict(color=C_REF_, width=1.5, dash="dash"),
                     annotation_text=f"promedio {sp_mean:,.0f}", annotation_position="top left")
    if sp.min() < 0 < sp.max():
        fig_sp.add_hline(y=0, line=dict(color="white", width=1.5))
    fig_sp.add_annotation(x=sp.index[-1], y=sp_last, text=f"<b>{sp_last:,.0f}</b>",
                          showarrow=False, xanchor="left", xshift=8, font=dict(color=C_SP_, size=13))
    fig_sp.update_layout(xaxis_title="", yaxis_title="bps", hovermode="x unified",
                         showlegend=False, margin=dict(r=70))
    fig_sp.update_yaxes(gridcolor="rgba(255,255,255,0.1)")
    st.markdown(f"#### 2 · Spread {code_a} − {code_b}")
    st.plotly_chart(fig_sp, use_container_width=True, key="embi_spread")

    # 3. Distribucion. Se arman los bins a mano (en vez de go.Histogram) para poder
    # pintar de otro color el bin donde cae el valor de hoy.
    _cnt, _edges = np.histogram(sp.values.astype(float), bins=embi_bins)
    _ctr = (_edges[:-1] + _edges[1:]) / 2
    _k = int(np.clip(np.searchsorted(_edges, sp_last, side="right") - 1, 0, len(_cnt) - 1))
    _colors = [C_NOW_ if i == _k else C_BAR_ for i in range(len(_cnt))]
    fig_hi = go.Figure(go.Bar(
        x=_ctr, y=_cnt, width=np.diff(_edges) * 0.92, marker_color=_colors,
        customdata=np.stack([_edges[:-1], _edges[1:]], axis=-1),
        hovertemplate="%{customdata[0]:,.0f} a %{customdata[1]:,.0f} bps<br>%{y:,.0f} dias<extra></extra>",
    ))
    fig_hi.add_vline(x=float(sp_last), line=dict(color=C_NOW_, width=2.5),
                     annotation_text=f"<b>hoy {sp_last:,.0f} · pct {sp_pct:.0f}</b>",
                     annotation_position="top", annotation_font=dict(color=C_NOW_))
    for _x, _lab in ((sp_med, "mediana"), (sp_p10, "p10"), (sp_p90, "p90")):
        fig_hi.add_vline(x=float(_x), line=dict(color=C_REF_, width=1, dash="dash"),
                         annotation_text=f"{_lab} {_x:,.0f}", annotation_position="bottom",
                         annotation_font=dict(size=11, color="rgba(255,255,255,0.7)"))
    fig_hi.update_layout(xaxis_title=f"Spread {code_a} − {code_b} (bps)", yaxis_title="Dias",
                         showlegend=False, bargap=0)
    fig_hi.update_yaxes(gridcolor="rgba(255,255,255,0.1)")
    fig_hi.update_xaxes(gridcolor="rgba(255,255,255,0.05)")
    st.markdown("#### 3 · Distribucion del spread y donde esta hoy")
    st.plotly_chart(fig_hi, use_container_width=True, key="embi_hist")
    st.caption(f"min {sp.min():,.0f} · p10 {sp_p10:,.0f} · mediana {sp_med:,.0f} · "
               f"promedio {sp_mean:,.0f} · p90 {sp_p90:,.0f} · max {sp.max():,.0f} bps — "
               f"el valor de hoy ({sp_last:,.0f}) esta en el percentil {sp_pct:.0f}: {lectura}.")

    with st.expander("📄 Datos"):
        _tbl = pd.DataFrame({code_a: sub[name_a], code_b: sub[name_b],
                             f"{code_a}−{code_b}": sub[name_a] - sub[name_b]})
        st.dataframe(_tbl.sort_index(ascending=False), use_container_width=True)
        st.download_button("⬇️ Descargar CSV", _tbl.to_csv().encode("utf-8"),
                           file_name=f"EMBI_{code_a}_{code_b}_{d0:%Y%m%d}_{d1:%Y%m%d}.csv",
                           mime="text/csv", key="embi_dl")

    st.stop()

# ── VALUATION VIEW ────────────────────────────────────────────────────────────
def _val_stats(series, years=10, monthly=True):
    """Distribucion de los ultimos `years` anios mas el valor corriente.

    La distribucion se arma en base mensual (ultimo dato de cada mes) para que las
    series diarias (FX, MSCI, EMBI) y las mensuales (REER) tengan un n comparable y
    el ruido diario no domine los percentiles. El "actual" es siempre la ultima
    observacion cruda, asi no se pierde frescura por el resampleo.

    Cuando la serie tiene menos de 24 meses la distribucion cae a la serie cruda
    (con 11 puntos mensuales los cuantiles no significan nada), pero el `n_months`
    que se reporta sigue siendo el conteo de meses: es lo unico comparable entre
    filas. `n` queda como el tamanio real de la muestra usada para los cuantiles."""
    s = pd.to_numeric(series, errors="coerce").dropna()
    if s.empty:
        return None
    last_val, last_date = float(s.iloc[-1]), s.index[-1]
    window = s.loc[s.index >= last_date - pd.DateOffset(years=years)]
    if window.empty:
        return None
    # El conteo mensual se calcula siempre, incluso cuando la distribucion termina
    # siendo diaria: es la medida de historia que se reporta y tiene que ser la misma
    # unidad en todas las filas para poder compararlas.
    try:
        m = window.resample("ME").last().dropna()
    except ValueError:
        m = window.resample("M").last().dropna()
    dist = window
    if monthly and len(m) >= 24:      # con pocos puntos mensuales conviene la serie cruda
        dist = m
    if len(dist) < 8:
        return None
    q = dist.quantile([0.01, 0.10, 0.50, 0.90, 0.99])
    # percentil mid-rank del valor actual (menos sesgado justo en los extremos)
    pct = float(((dist < last_val).mean() + (dist <= last_val).mean()) / 2 * 100)
    lo, hi = float(dist.min()), float(dist.max())
    return dict(min=lo, p01=float(q.loc[0.01]), p10=float(q.loc[0.10]),
                med=float(q.loc[0.50]), p90=float(q.loc[0.90]),
                p99=float(q.loc[0.99]), max=hi, last=last_val, pct=pct,
                n=int(len(dist)), n_months=int(len(m)),
                basis=("monthly" if dist is m else "daily"),
                last_date=last_date,
                start=dist.index[0], end=dist.index[-1],
                ratio=(hi / lo if lo > 0 else float("inf")))


# Cuantas observaciones como maximo se arrastra un benchmark de otro calendario. Cinco
# cubre feriados y semanas cortas; mas que eso ya seria un hueco de datos, no un feriado.
_VAL_BENCH_FFILL_LIMIT = 5


def _val_series(spec, df_v, country, bench_df=None):
    """Serie a evaluar para una fila: el nivel del indicador, o su ratio/diferencia
    contra un benchmark si la fila es relativa.

    Devuelve (serie, motivo). `motivo` es None si salio bien, o un texto explicando que
    falto. Importa distinguir "el pais no tiene el indicador" de "falta el benchmark":
    si no, las dos se ven igual en el grafico y no hay forma de saber si el problema es
    de cobertura del pais o de la serie de referencia (que suele ser un dato viejo en
    cache tras agregar la columna al archivo).

    Los huecos del benchmark no corrompen el resultado: la fecha sale NaN y se descarta,
    nunca se interpola. Lo que queda sin cubrir aca es cuanto se perdio, y eso se mide
    en la vista contra la ventana de analisis (ver el aviso de huecos)."""
    if df_v is None or df_v.empty or country not in df_v.columns:
        return None, "sin datos del pais"
    s = pd.to_numeric(df_v[country], errors="coerce")
    if isinstance(s, pd.DataFrame):          # columnas duplicadas: tomar la primera
        s = s.iloc[:, 0]

    bench = None
    if spec.get("bench_col"):
        if spec["bench_col"] not in df_v.columns:
            return None, f"falta el benchmark: {spec['bench_col']} (proba 🔄 Refresh Data)"
        bench = pd.to_numeric(df_v[spec["bench_col"]], errors="coerce")
    elif spec.get("bench_yahoo"):
        if bench_df is None or spec["bench_yahoo"] not in bench_df.columns:
            return None, f"falta el benchmark: {spec['bench_yahoo']} (proba 🔄 Refresh Data)"
        # El benchmark viene de otra hoja, con su propio calendario: se alinea al indice
        # del pais arrastrando el ultimo valor, pero con LIMITE. Sin limite, un hueco
        # largo (un pull de Yahoo que falla) propagaria un precio viejo en silencio y
        # distorsionaria el ratio; con limite, el hueco sale NaN y la fecha se descarta,
        # que es visible en la cobertura y en el n de la tabla.
        bench = pd.to_numeric(bench_df[spec["bench_yahoo"]], errors="coerce")
        bench = (bench.reindex(s.index.union(bench.index))
                      .ffill(limit=_VAL_BENCH_FFILL_LIMIT).reindex(s.index))

    if bench is None:
        return s.dropna(), None

    if isinstance(bench, pd.DataFrame):
        bench = bench.iloc[:, 0]
    if spec.get("bench_op") == "diff":
        s = s - bench
    else:
        s = s / bench.replace(0, np.nan)
    s = (s * spec.get("bench_scale", 1)).dropna()     # 100 para pasar de p.p. a bps
    if s.empty:
        # el pais y el benchmark existen pero no se solapan en ninguna fecha
        return None, "sin solape con el benchmark"
    return s, None


def _val_bucket(v):
    """v = percentil de valuacion (0 = barato, 100 = caro) -> (etiqueta, color)."""
    if v >= 80: return "EXPENSIVE", "#ED483F"
    if v >= 60: return "Rich",      "#E08A5A"
    if v > 40:  return "Fair",      "#C9C9C9"
    if v > 20:  return "Cheap-ish", "#8FCBA4"
    return "CHEAP", "#6BBC88"


def _val_pct(row, orient):
    """Percentil de valuacion de una fila: 0 = barato, 100 = caro. Con la orientacion
    de precio de activo, las series donde el valor alto es barato (FX, spreads, yields)
    se dan vuelta; sin ella se devuelve el percentil crudo del indicador."""
    raw = row["stats"]["pct"]
    return raw if (row["direction"] == "high" or not orient) else 100 - raw


def _val_figure(rows, orient):
    """Grafico de velas horizontales: una fila por indicador, cada una escalada a su
    propio rango p1–p99 para que indicadores con unidades distintas sean comparables."""
    fig_v = go.Figure()
    wl_x, wl_y, bx_x, bx_y = [], [], [], []
    med_x, med_y, cap_x, cap_y = [], [], [], []
    cur_x, cur_y, cur_c, cur_cd, cur_sym = [], [], [], [], []
    y_labels, annos, verdicts = [], [], []
    # Cuanto se le permite al marcador salirse de la escala p1–p99 antes de acotarlo.
    # Sin este tope un actual muy afuera (Bolivia: FX 11.18 vs p99 7.73, o sea 421 en
    # escala normalizada) estiraria el eje y dejaria la vela en un 20% del ancho.
    _OVER = 8.0

    def _n(v, lo, hi):
        return 50.0 if hi <= lo else (v - lo) / (hi - lo) * 100.0

    for r in rows:
        lab, st_, fmt = r["label"], r["stats"], r["fmt"]
        if st_ is None:
            y_labels.append(lab)
            annos.append(dict(x=50, y=lab, text=r.get("missing") or "sin datos suficientes",
                              showarrow=False, font=dict(color="#888", size=12)))
            continue
        y_labels.append(lab)
        # La escala de cada fila va de p1 a p99, no de min a max: asi un tick corrupto
        # o un outlier aislado no estira el eje y aplasta toda la distribucion.
        # El actual puede caer FUERA de ese rango (p.ej. EMBI en minimos) y en ese caso
        # el marcador se dibuja mas alla del bigote, que es justamente la senal.
        lo, hi = st_["p01"], st_["p99"]
        val_pct = _val_pct(r, orient)
        bname, bcol = _val_bucket(val_pct)

        # En FX, spreads y yields el valor alto significa BARATO, asi que con la
        # orientacion de precio de activo esas filas se dibujan con el eje invertido.
        # De esa forma "a la derecha = caro" vale para todas las filas y alcanza con
        # buscar el marcador mas a la derecha para ver que esta mas caro.
        flip = orient and r["direction"] == "low"
        _x = (lambda v: 100.0 - _n(v, lo, hi)) if flip else (lambda v: _n(v, lo, hi))
        # con el eje invertido las puntas cambian de lado: a la izquierda queda p99
        lo_lbl, hi_lbl = (hi, lo) if flip else (lo, hi)

        # Posicion real del actual y posicion dibujada (acotada a la banda de desborde).
        # Si hubo que acotarla, el marcador pasa a ser un triangulo apuntando hacia
        # afuera para avisar que el valor esta fuera de escala; el numero real igual se
        # muestra en el chip y en el hover.
        _ncur  = _x(st_["last"])
        _ndraw = min(max(_ncur, -_OVER), 100 + _OVER)
        if _ncur > 100 + _OVER:
            cur_sym.append("triangle-right")
        elif _ncur < -_OVER:
            cur_sym.append("triangle-left")
        else:
            cur_sym.append("diamond")

        wl_x += [0, 100, None];                       wl_y += [lab, lab, None]
        bx_x += [_x(st_["p10"]), _x(st_["p90"]), None]
        bx_y += [lab, lab, None]
        med_x.append(_x(st_["med"]));                 med_y.append(lab)
        cap_x += [0, 100];                            cap_y += [lab, lab]
        cur_x.append(_ndraw);                         cur_y.append(lab)
        cur_c.append(bcol)
        cur_cd.append([format(st_["last"], fmt), format(st_["p01"], fmt), format(st_["p10"], fmt),
                       format(st_["med"], fmt), format(st_["p90"], fmt), format(st_["p99"], fmt),
                       f"{st_['pct']:.0f}", f"{val_pct:.0f}", bname, st_["n_months"],
                       _fmt_period(st_["last_date"]), format(st_["min"], fmt),
                       format(st_["max"], fmt)])

        # Las etiquetas de p1/p99 y la mediana van DEBAJO de la linea (yshift -18) y el valor actual
        # ARRIBA (yshift +20), asi ninguna compite horizontalmente con un marcador
        # parado en la punta o desbordado. Tres bandas limpias: chip arriba, marcas en
        # la linea, extremos abajo.
        annos.append(dict(x=0, y=lab, text=format(lo_lbl, fmt), showarrow=False,
                          xanchor="center", yshift=-18, font=dict(color="#9A9A9A", size=11)))
        annos.append(dict(x=100, y=lab, text=format(hi_lbl, fmt), showarrow=False,
                          xanchor="center", yshift=-18, font=dict(color="#9A9A9A", size=11)))
        # La mediana va debajo de su marca, en blanco como ella. Mas abajo que los extremos
        # (-28 vs -18) porque la marca mide 26px y a -18 el numero la toca.
        annos.append(dict(x=_x(st_["med"]), y=lab, text=format(st_["med"], fmt), showarrow=False,
                          xanchor="center", yshift=-28, font=dict(color="#FFFFFF", size=11)))
        annos.append(dict(x=_ndraw, y=lab, text=f"<b>{format(st_['last'], fmt)}</b>",
                          showarrow=False, yshift=20, font=dict(color=bcol, size=13),
                          bgcolor="rgba(0,0,0,0.55)", borderpad=2))
        verdicts.append((lab, f"p{val_pct:.0f} · {bname}", bcol))

    # El eje se estira para dar lugar a los marcadores que caen fuera de p1–p99, y la
    # columna de veredictos se ancla a la derecha del mas extremo para que quede
    # alineada en todas las filas.
    _fin = [x for x in cur_x if x is not None and np.isfinite(x)]
    x_verdict = max(113.0, max(_fin) + 9) if _fin else 113.0
    x_left    = min(-13.0, min(_fin) - 9) if _fin else -13.0
    for lab, txt, col in verdicts:
        annos.append(dict(x=x_verdict, y=lab, text=txt, showarrow=False,
                          xanchor="left", font=dict(color=col, size=12)))

    # Leyenda de direccion: con la orientacion activada la derecha es caro en todas las
    # filas; sin ella el eje es el valor crudo del indicador y la direccion no es unica.
    annos.append(dict(
        xref="paper", yref="paper", x=1, y=1.03, xanchor="right", yanchor="bottom",
        showarrow=False, font=dict(size=12),
        text=("<span style='color:#6BBC88'>◀ barato</span>"
              "<span style='color:#9A9A9A'>&#160;&#160;·&#160;&#160;</span>"
              "<span style='color:#ED483F'>caro ▶</span>")
             if orient else
             "<span style='color:#9A9A9A'>◀ valor bajo · valor alto ▶</span>"))

    fig_v.add_trace(go.Scatter(x=wl_x, y=wl_y, mode="lines", name="p1–p99",
                               line=dict(color="rgba(255,255,255,0.40)", width=2),
                               hoverinfo="skip", connectgaps=False))
    fig_v.add_trace(go.Scatter(x=cap_x, y=cap_y, mode="markers", showlegend=False,
                               marker=dict(symbol="line-ns", size=16,
                                           line=dict(color="rgba(255,255,255,0.40)", width=2)),
                               hoverinfo="skip"))
    fig_v.add_trace(go.Scatter(x=bx_x, y=bx_y, mode="lines", name="p10–p90",
                               line=dict(color="rgba(50,69,185,0.55)", width=16),
                               hoverinfo="skip", connectgaps=False))
    fig_v.add_trace(go.Scatter(x=med_x, y=med_y, mode="markers", name="median",
                               marker=dict(symbol="line-ns", size=26,
                                           line=dict(color="#FFFFFF", width=3)),
                               hoverinfo="skip"))
    fig_v.add_trace(go.Scatter(
        x=cur_x, y=cur_y, mode="markers", name="current",
        marker=dict(symbol=cur_sym, size=15, color=cur_c,
                    line=dict(color="#0E1117", width=2)),   # anillo de 2px contra el fondo
        customdata=cur_cd,
        hovertemplate=("<b>%{y}</b><br>Actual: %{customdata[0]} (%{customdata[10]})<br>"
                       "max: %{customdata[12]}<br>p99: %{customdata[5]}<br>"
                       "p90: %{customdata[4]}<br>median: %{customdata[3]}<br>"
                       "p10: %{customdata[2]}<br>p1: %{customdata[1]}<br>"
                       "min: %{customdata[11]}<br>"
                       "Percentil crudo: %{customdata[6]}<br>"
                       "<b>Valuacion: p%{customdata[7]} · %{customdata[8]}</b><br>"
                       "n = %{customdata[9]} meses<extra></extra>")))

    fig_v.update_layout(
        # 80px por fila: alcanza para el chip (+20) y la etiqueta de extremo (-18) sin
        # que se toquen entre filas contiguas
        height=140 + 80 * max(len(y_labels), 1),
        margin=dict(l=10, r=60, t=30, b=40),
        xaxis=dict(range=[x_left, x_verdict + 39], showgrid=False, zeroline=False,
                   showticklabels=False, title=None),
        yaxis=dict(categoryorder="array", categoryarray=y_labels[::-1],
                   showgrid=False, zeroline=False, ticksuffix="  "),
        annotations=annos,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        hoverlabel=dict(font_size=13),
    )
    return fig_v


def _val_table(rows, orient):
    """Tabla con los numeros exactos de cada fila, indexada por indicador."""
    tbl = []
    for r in rows:
        st_, fmt = r["stats"], r["fmt"]
        if st_ is None:
            tbl.append({"Indicator": r["label"], "Min": "—", "p1": "—", "p10": "—",
                        "Median": "—", "p90": "—", "p99": "—", "Max": "—", "Current": "—",
                        "Pctile": "—", "Valuation": "—", "From": "—", "As of": "—",
                        "n (meses)": "—"})
            continue
        val_pct = _val_pct(r, orient)
        bname, _ = _val_bucket(val_pct)
        tbl.append({"Indicator": r["label"],
                    "Min": format(st_["min"], fmt), "p1": format(st_["p01"], fmt),
                    "p10": format(st_["p10"], fmt), "Median": format(st_["med"], fmt),
                    "p90": format(st_["p90"], fmt), "p99": format(st_["p99"], fmt),
                    "Max": format(st_["max"], fmt), "Current": format(st_["last"], fmt),
                    "Pctile": f"{st_['pct']:.0f}", "Valuation": f"p{val_pct:.0f} · {bname}",
                    # "From" = arranque real de la distribucion, que no siempre coincide
                    # con la ventana pedida (hay series que empiezan mucho despues).
                    # str() en n para que la columna no mezcle int con el "—" de las
                    # filas sin datos: pyarrow no puede serializar eso y Streamlit avisa.
                    # n va en meses (no en tamanio de muestra) para que las filas sean
                    # comparables: si fuera el tamanio de muestra, una serie de 10 meses
                    # en base diaria mostraria 315 contra los 121 de una de 10 anios.
                    "From": _fmt_period(st_["start"]),
                    "As of": _fmt_period(st_["last_date"]),
                    "n (meses)": str(st_["n_months"])})
    return pd.DataFrame(tbl).set_index("Indicator")


if view_mode == "📐 Valuation":
    # Cargar los indicadores (cacheados) y armar el universo de paises
    val_data, val_avail = {}, set()
    for spec in VALUATION_SPECS:
        df_v = load_df_for_metric(spec["db"], spec["metric"])
        val_data[spec["label"]] = df_v
        if not df_v.empty:
            val_avail |= {c for c in df_v.columns if str(c) != "nan"}

    # Benchmark de las filas relativas que salen de la hoja de agregados de Yahoo
    val_bench = None
    if any(sp.get("bench_yahoo") for sp in VALUATION_SPECS):
        try:
            val_bench = load_yahoo_agg_raw(
                os.path.join(DB_BASE_PATH, "Yahoo", "Yahoo_Prices.xlsx").replace("\\", "/"))
        except Exception:
            val_bench = None

    if not val_avail:
        st.error("No se pudo cargar ninguno de los indicadores.")
        st.stop()

    # Solo paises reales: las bases traen columnas que son agregados (EMBI, HY, IG) y no
    # tienen que aparecer en el selector de pais.
    _real = {n for n in list(iso_dicts["ISO3"].values()) + list(iso_dicts["ISO2"].values())
             if str(n) != "nan"}
    val_countries = sorted([c for c in val_avail if c in _real], key=str.casefold) \
                    or sorted(val_avail, key=str.casefold)
    _val_default = val_countries.index("Brazil") if "Brazil" in val_countries else 0
    val_country = st.sidebar.selectbox("🌍 Select Country:", val_countries,
                                       index=_val_default, key="val_country")

    st.sidebar.header("⚙️ Settings")
    val_years = st.sidebar.selectbox("Lookback (years):", [5, 10, 15, 20], index=1, key="val_yrs")
    val_basis = st.sidebar.radio("Distribution basis:", ["Monthly", "Daily / raw"],
                                 index=0, horizontal=True, key="val_basis")
    val_orient = st.sidebar.checkbox("Asset-price orientation", value=True, key="val_orient",
                                     help="Invierte spreads y yields para que en todos los casos "
                                          "'alto' signifique CARO. Si lo destildas, se muestra "
                                          "el percentil crudo del indicador.")
    val_monthly = (val_basis == "Monthly")

    st.markdown(f"## {val_country} — Valuation vs own history")
    st.caption(f"Ventana: ultimos {val_years} anios · distribucion en base "
               f"{'mensual (fin de mes)' if val_monthly else 'diaria (dato crudo)'} · "
               f"cada barra esta escalada a su propio rango p1–p99, por eso indicadores "
               f"con unidades distintas son comparables. "
               + ("**La derecha es caro en todas las filas**: el eje de FX, spreads y "
                  "yields se invierte (valor alto = moneda debil / spread ancho = "
                  "barato), asi que el marcador mas a la derecha es el mas caro. "
                  if val_orient else
                  "El eje es el valor crudo del indicador, asi que la direccion no es la "
                  "misma en todas las filas (activa la orientacion de precio de activo "
                  "para que la derecha sea caro en todas). ") +
               f"Un marcador mas alla de la punta del bigote = el actual esta fuera del "
               f"rango p1–p99; si aparece como triangulo (▶ ◀) esta tan afuera que hubo "
               f"que acotarlo para no romper la escala — el valor real igual se muestra.")

    rows = []
    for spec in VALUATION_SPECS:
        s, _why = _val_series(spec, val_data.get(spec["label"]), val_country, val_bench)
        _stats = None if s is None else _val_stats(s, val_years, val_monthly)
        if s is not None and _stats is None:
            _why = f"muy pocos datos en la ventana de {val_years} anios"
        rows.append(dict(label=spec["label"], fmt=spec["fmt"], direction=spec["direction"],
                         trend_warn=spec["trend_warn"], note=spec["note"],
                         rel=bool(spec.get("bench_col") or spec.get("bench_yahoo")),
                         series=s, missing=_why, stats=_stats))

    if all(r["stats"] is None for r in rows):
        st.warning(f"No hay datos suficientes para {val_country} en ninguno de los indicadores.")
        st.stop()

    # Dos bloques separados. Mezclarlos en un solo grafico confunde las dos lecturas:
    # el nivel dice si el activo esta caro contra su propia historia, y el relativo si
    # lo esta contra su benchmark — un spread puede estar en minimos de 10 anios y aun
    # asi estar en la mediana contra el indice, porque comprimio todo el asset class.
    VAL_SECTIONS = [
        ("abs", "📊 Nivel absoluto",
         "Cada indicador contra su propio nivel historico.",
         [r for r in rows if not r["rel"]]),
        ("rel", "⚖️ Relativo al benchmark",
         "El indicador dividido su benchmark (EMBI global, EEM), para separar lo "
         "idiosincratico del movimiento del asset class.",
         [r for r in rows if r["rel"]]),
    ]

    for _tag, _title, _blurb, _rws in VAL_SECTIONS:
        if not _rws:
            continue
        st.markdown(f"### {_title}")
        st.caption(_blurb)
        st.plotly_chart(_val_figure(_rws, val_orient), use_container_width=True,
                        config={"displayModeBar": False}, key=f"valfig_{_tag}")

        # Lectura directa: que esta caro y que esta barato dentro de este bloque.
        # Con una sola fila con datos los dos tiles dirian lo mismo, asi que se omiten.
        _scored = sorted(((r["label"], _val_pct(r, val_orient))
                          for r in _rws if r["stats"] is not None),
                         key=lambda t: t[1], reverse=True)
        if len(_scored) >= 2:
            c_rich, c_cheap = st.columns(2)
            c_rich.metric("Mas caro vs su historia", _scored[0][0], f"p{_scored[0][1]:.0f}")
            c_cheap.metric("Mas barato vs su historia", _scored[-1][0], f"p{_scored[-1][1]:.0f}")

        st.dataframe(_val_table(_rws, val_orient), use_container_width=True)

        # Aviso cuando la historia efectiva es mucho mas corta que la ventana pedida:
        # hay series que arrancan bastante despues, asi que su "percentil de 10 anios"
        # puede salir de dos anios de datos y no ser comparable al resto.
        _short = []
        for r in _rws:
            st_ = r["stats"]
            if st_ is None:
                continue
            _yrs = (st_["end"] - st_["start"]).days / 365.25
            if _yrs < val_years * 0.6:
                _short.append(f"**{r['label']}**: {_yrs:.1f} anios "
                              f"(desde {_fmt_period(st_['start'])}, "
                              f"n={st_['n_months']} meses)")
        if _short:
            st.caption("⚠️ Ojo: estos indicadores tienen menos historia que la ventana de "
                       f"{val_years} anios pedida, asi que su percentil sale de una muestra "
                       "mas corta y no es del todo comparable con el resto — "
                       + " · ".join(_short))

        # Huecos DENTRO de la ventana: se comparan los meses con dato contra los meses
        # que abarca la serie. Un hueco no corrompe nada (la fecha sale NaN y se
        # descarta, nunca se interpola). El umbral en 95% esta calibrado sobre huecos
        # inyectados a mano en el EMBI global: 3 meses faltantes dan 98% y mueven la
        # mediana 0 bps (no vale avisar), un anio da 91% y la mueve 5 bps, dos anios
        # dan 81%. O sea que avisa recien cuando falta un pedazo real de historia.
        _holes = []
        for r in _rws:
            st_ = r["stats"]
            if st_ is None:
                continue
            _sp = (st_["end"].to_period("M") - st_["start"].to_period("M")).n + 1
            if _sp > 0 and st_["n_months"] / _sp < 0.95:
                _holes.append(f"**{r['label']}**: {st_['n_months']} meses con dato de "
                              f"{_sp} que abarca ({st_['n_months']/_sp*100:.0f}%)")
        if _holes:
            st.caption("⚠️ Huecos en la serie: faltan meses dentro del tramo analizado, "
                       "asi que el percentil sale de menos datos de los que sugiere la "
                       "ventana (no se interpola, las fechas sin dato se descartan) — "
                       + " · ".join(_holes))

        # Aviso para series nominales con drift estructural (alta inflacion): el
        # percentil del FX spot no dice nada de valuacion porque es casi monotona.
        for r in _rws:
            if r["trend_warn"] and r["stats"] is not None and r["stats"]["ratio"] > 3:
                st.warning(
                    f"⚠️ **{r['label']}**: en {val_years} anios el spot nominal se movio "
                    f"{r['stats']['ratio']:.1f}x (min {format(r['stats']['min'], r['fmt'])} → "
                    f"max {format(r['stats']['max'], r['fmt'])}). Con esa inflacion la serie "
                    f"es casi monotona, asi que su percentil mide *tendencia*, no valuacion. "
                    f"Para este pais leer el REER."
                )
        st.divider()

    with st.expander("📈 Ver la historia detras de cada vela"):
        for r in rows:
            st_ = r["stats"]
            if st_ is None:
                continue
            s_h = r["series"]          # ya es el nivel o el ratio, segun la fila
            if s_h is None or s_h.empty:
                continue
            s_h = s_h.loc[s_h.index >= st_["last_date"] - pd.DateOffset(years=val_years)]
            fig_h = go.Figure(go.Scatter(x=s_h.index, y=s_h.values, mode="lines",
                                         name=r["label"], line=dict(color="#6BBC88", width=1.6)))
            for lvl, col, dash, nm in [(st_["p99"], "#ED483F", "dot", "p99"),
                                       (st_["p90"], "#E08A5A", "dash", "p90"),
                                       (st_["med"], "#FFFFFF", "dash", "median"),
                                       (st_["p10"], "#8FCBA4", "dash", "p10"),
                                       (st_["p01"], "#6BBC88", "dot", "p1")]:
                fig_h.add_hline(y=lvl, line=dict(color=col, width=1, dash=dash),
                                annotation_text=nm, annotation_position="right",
                                annotation_font=dict(color=col, size=10))
            fig_h.update_layout(height=240, margin=dict(l=10, r=50, t=34, b=20),
                                showlegend=False, title=dict(text=r["label"], font=dict(size=14)))
            st.plotly_chart(fig_h, use_container_width=True,
                            config={"displayModeBar": False}, key=f"valhist_{r['label']}")
        st.caption(" · ".join(f"**{r['label']}** — {r['note']}" for r in rows))

    st.stop()

# ── CROSS VARIABLE VIEW ───────────────────────────────────────────────────────
if view_mode == "🔀 Cross Variable":
    cv_cat_list = list(CV_VARIABLES.keys())

    st.sidebar.header("⚙️ Variables")
    st.sidebar.markdown("**Variable X (horizontal axis):**")
    xcv_cat  = st.sidebar.selectbox("xcv_cat", cv_cat_list, label_visibility="collapsed", key="cvx_cat")
    xcv_opts = {label: (db, met) for label, db, met in CV_VARIABLES[xcv_cat]}
    xcv_label = st.sidebar.selectbox("xcv_met", list(xcv_opts.keys()), label_visibility="collapsed", key="cvx_met")
    xdb, xmet = xcv_opts[xcv_label]
    _cv_transform_opts = ["Level", "Δ from date", "% Δ from date"]
    x_transform = st.sidebar.selectbox("X transform:", _cv_transform_opts, key="cvx_transform", label_visibility="visible")
    x_from_date = None
    if x_transform != "Level":
        x_from_date = st.sidebar.date_input("X: from date", key="cvx_from_date",
                                             value=(pd.Timestamp.today() - pd.DateOffset(years=1)).date())

    st.sidebar.markdown("**Variable Y (vertical axis):**")
    ycv_cat  = st.sidebar.selectbox("ycv_cat", cv_cat_list, label_visibility="collapsed", key="cvy_cat", index=min(1, len(cv_cat_list)-1))
    ycv_opts = {label: (db, met) for label, db, met in CV_VARIABLES[ycv_cat]}
    ycv_label = st.sidebar.selectbox("ycv_met", list(ycv_opts.keys()), label_visibility="collapsed", key="cvy_met")
    ydb, ymet = ycv_opts[ycv_label]
    y_transform = st.sidebar.selectbox("Y transform:", _cv_transform_opts, key="cvy_transform", label_visibility="visible")
    y_from_date = None
    if y_transform != "Level":
        y_from_date = st.sidebar.date_input("Y: from date", key="cvy_from_date",
                                             value=(pd.Timestamp.today() - pd.DateOffset(years=1)).date())

    st.sidebar.divider()
    st.sidebar.header("🌍 Countries")

    df_x = load_df_for_metric(xdb, xmet)
    df_y = load_df_for_metric(ydb, ymet)

    valid_names_cv = set(iso_dicts["ISO3"].values()) | set(iso_dicts["ISO2"].values())
    valid_names_cv.discard("nan")
    common_countries = sorted(
        [c for c in df_x.columns if c in df_y.columns and str(c) in valid_names_cv],
        key=str.casefold
    )

    cv_sc_key = "cv_countries"
    if cv_sc_key in st.session_state:
        st.session_state[cv_sc_key] = [c for c in st.session_state[cv_sc_key] if c in common_countries]

    _avail_cats_cv = [k for k in GROUP_CATEGORIES if GROUP_CATEGORIES[k]]
    _cv_grp_type = st.sidebar.radio("", _avail_cats_cv, horizontal=True,
                                    label_visibility="collapsed", key="cv_grp_type")
    if _cv_grp_type == "FX Regime":
        render_fx_regime_panel(iso_dicts["ISO3"])
    fx_regime_note()
    _cv_grp_opts = ["—"] + [g for g in GROUP_CATEGORIES[_cv_grp_type] if g in COUNTRY_GROUPS]
    cv_group = st.sidebar.selectbox("", _cv_grp_opts, label_visibility="collapsed", key="cv_grp")
    col_add, col_clear = st.sidebar.columns(2)
    if col_add.button("➕ Add", key="cv_add"):
        if cv_group != "—":
            names_to_add = _resolve_group(cv_group, iso_dicts["ISO3"], common_countries)
            st.session_state[cv_sc_key] = sorted(
                set(st.session_state.get(cv_sc_key, [])) | set(names_to_add), key=str.casefold
            )
    if col_clear.button("🗑️ Clear", key="cv_clear"):
        st.session_state[cv_sc_key] = []

    cv_countries = st.sidebar.multiselect("Select countries:", options=common_countries, key=cv_sc_key)

    def _transform_label(transform, from_date):
        if transform == "Level":
            return ""
        date_str = pd.Timestamp(from_date).strftime("%b %Y")
        prefix = "Δ" if transform == "Δ from date" else "% Δ"
        return f" ({prefix} since {date_str})"

    x_label = f"{xcv_cat} · {xcv_label}{_transform_label(x_transform, x_from_date)}"
    y_label = f"{ycv_cat} · {ycv_label}{_transform_label(y_transform, y_from_date)}"
    st.markdown("### Cross Variable")
    st.caption(f"X: {x_label}  ·  Y: {y_label}")

    tab_scatter, tab_dual = st.tabs(["🔵 Scatter", "↔️ Dual Axis"])

    with tab_scatter:
        if not cv_countries:
            st.warning("👈 Please select at least one country.")
        elif df_x.empty or df_y.empty:
            st.warning("Could not load data for one or both variables.")
        else:
            col_date, col_tol = st.columns([2, 1])
            all_min = min(
                df_x[[c for c in cv_countries if c in df_x.columns]].dropna(how="all").index.min(),
                df_y[[c for c in cv_countries if c in df_y.columns]].dropna(how="all").index.min()
            )
            ref_default = pd.Timestamp.today()

            ref_date   = col_date.date_input("Reference date:", value=ref_default.date(),
                                             min_value=all_min.date(),
                                             max_value=pd.Timestamp.today().date(), key="cv_refdate")
            tol_months = col_tol.selectbox("Stale data warning (months):", [6, 12, 24, 36], index=1, key="cv_tol")
            ref_ts = pd.Timestamp(ref_date)

            def _get_cv_value(series, transform, from_date, ref_ts):
                """Return (value, date_str) applying level / Δ / %Δ transform."""
                w = series[series.index <= ref_ts]
                if w.empty:
                    return None, None
                v_ref  = w.iloc[-1]
                d_ref  = w.index[-1]
                if transform == "Level":
                    return v_ref, d_ref
                from_ts = pd.Timestamp(from_date)
                w_from = series[series.index <= from_ts]
                if w_from.empty:
                    return None, None
                v_from = w_from.iloc[-1]
                if transform == "Δ from date":
                    return v_ref - v_from, d_ref
                # "% Δ from date"
                if v_from == 0 or pd.isna(v_from):
                    return None, None
                return (v_ref / v_from - 1) * 100, d_ref

            rows = []
            for country in cv_countries:
                sx = df_x[country].dropna() if country in df_x.columns else pd.Series(dtype=float)
                sy = df_y[country].dropna() if country in df_y.columns else pd.Series(dtype=float)
                xv, xd = _get_cv_value(sx, x_transform, x_from_date, ref_ts)
                yv, yd = _get_cv_value(sy, y_transform, y_from_date, ref_ts)
                if xv is not None and yv is not None:
                    stale = ((ref_ts - xd).days > tol_months * 30 or
                             (ref_ts - yd).days > tol_months * 30)
                    rows.append({"country": country, "x_val": xv, "y_val": yv,
                                 "x_date": _fmt_period(xd, sx.index),
                                 "y_date": _fmt_period(yd, sy.index),
                                 "stale": stale})

            if not rows:
                st.warning(f"No data available before {ref_date}.")
            else:
                sdf  = pd.DataFrame(rows)
                xfmt = DATABASES[xdb]["metrics"][xmet].get("fmt", ".2f")
                yfmt = DATABASES[ydb]["metrics"][ymet].get("fmt", ".2f")

                fresh = sdf[~sdf["stale"]]
                stale = sdf[sdf["stale"]]

                fig_sc = go.Figure()
                for subset, color, opacity, name in [
                    (fresh, "#6BBC88", 1.0,  "Current"),
                    (stale, "#96607D", 0.55, f"Stale (> {tol_months}m old)"),
                ]:
                    if subset.empty:
                        continue
                    fig_sc.add_trace(go.Scatter(
                        x=subset["x_val"], y=subset["y_val"],
                        mode="markers+text",
                        name=name,
                        text=subset["country"],
                        textposition="top center",
                        textfont=dict(size=11, color="white"),
                        marker=dict(size=9, color=color, opacity=opacity),
                        customdata=subset[["x_date", "y_date"]].values,
                        hovertemplate=(
                            "<b>%{text}</b><br>"
                            f"X: %{{x:{xfmt}}} (%{{customdata[0]}})<br>"
                            f"Y: %{{y:{yfmt}}} (%{{customdata[1]}})"
                            "<extra></extra>"
                        )
                    ))
                # ── Regression line ───────────────────────────────────────
                col_reg, col_regtype = st.columns([1, 2])
                show_reg  = col_reg.checkbox("Regression line", value=False, key="cv_show_reg")
                reg_type  = col_regtype.selectbox("Type:", ["Linear", "Quadratic", "Exponential"],
                                                   key="cv_reg_type", label_visibility="collapsed",
                                                   disabled=not show_reg)

                reg_caption = ""
                if show_reg and len(sdf) >= 3:
                    xs = sdf["x_val"].values.astype(float)
                    ys = sdf["y_val"].values.astype(float)
                    mask = np.isfinite(xs) & np.isfinite(ys)
                    xs_c, ys_c = xs[mask], ys[mask]
                    x_line = np.linspace(xs_c.min(), xs_c.max(), 200)

                    try:
                        if reg_type == "Linear":
                            coeffs = np.polyfit(xs_c, ys_c, 1)
                            y_line = np.polyval(coeffs, x_line)
                            y_hat  = np.polyval(coeffs, xs_c)
                            eq_str = f"y = {coeffs[0]:.3g}x + {coeffs[1]:.3g}"

                        elif reg_type == "Quadratic":
                            coeffs = np.polyfit(xs_c, ys_c, 2)
                            y_line = np.polyval(coeffs, x_line)
                            y_hat  = np.polyval(coeffs, xs_c)
                            eq_str = f"y = {coeffs[0]:.3g}x² + {coeffs[1]:.3g}x + {coeffs[2]:.3g}"

                        else:  # Exponential: fit log(y) = log(a) + b*x  (requires y > 0)
                            pos = ys_c > 0
                            if pos.sum() < 3:
                                raise ValueError("Exponential requires y > 0 for all points")
                            xs_e, ys_e = xs_c[pos], ys_c[pos]
                            coeffs = np.polyfit(xs_e, np.log(ys_e), 1)
                            a, b   = np.exp(coeffs[1]), coeffs[0]
                            y_line = a * np.exp(b * x_line)
                            y_hat  = a * np.exp(b * xs_e)
                            xs_c, ys_c = xs_e, ys_e   # for R² with same subset
                            eq_str = f"y = {a:.3g}·e^({b:.3g}x)"

                        # R²
                        ss_res = np.sum((ys_c - y_hat) ** 2)
                        ss_tot = np.sum((ys_c - ys_c.mean()) ** 2)
                        r2 = 1 - ss_res / ss_tot if ss_tot > 0 else float("nan")

                        fig_sc.add_trace(go.Scatter(
                            x=x_line, y=y_line,
                            mode="lines", name=f"{reg_type} fit",
                            line=dict(color="#ED483F", width=2, dash="dot"),
                            hoverinfo="skip",
                        ))
                        reg_caption = f"  ·  {reg_type} fit: {eq_str}  ·  R² = {r2:.3f}"

                    except Exception as e:
                        reg_caption = f"  ·  Regression error: {e}"

                fig_sc.update_layout(xaxis_title=x_label, yaxis_title=y_label, hovermode="closest")
                fig_sc.update_xaxes(gridcolor="rgba(255,255,255,0.1)", zeroline=True,
                                    zerolinecolor="rgba(255,255,255,0.35)", zerolinewidth=1)
                fig_sc.update_yaxes(gridcolor="rgba(255,255,255,0.1)", zeroline=True,
                                    zerolinecolor="rgba(255,255,255,0.35)", zerolinewidth=1)
                st.plotly_chart(fig_sc, use_container_width=True)
                n_stale = sdf["stale"].sum()
                st.caption(f"{len(sdf)}/{len(cv_countries)} countries with data · "
                           f"{n_stale} with data older than {tol_months} months (shown faded)"
                           + reg_caption)

    with tab_dual:
        if not cv_countries:
            st.warning("👈 Please select at least one country.")
        elif df_x.empty or df_y.empty:
            st.warning("Could not load data for one or both variables.")
        else:
            def to_monthly_ffill(df, countries):
                cols = [c for c in countries if c in df.columns]
                if not cols:
                    return pd.DataFrame()
                try:
                    return df[cols].resample('ME').last().ffill(limit=12)
                except ValueError:
                    return df[cols].resample('M').last().ffill(limit=12)

            mx = to_monthly_ffill(df_x, cv_countries)
            my = to_monthly_ffill(df_y, cv_countries)

            if mx.empty or my.empty:
                st.warning("No data available.")
            else:
                common_idx = mx.index.intersection(my.index)
                if common_idx.empty:
                    st.warning("No overlapping date range between the two variables.")
                else:
                    mx = mx.loc[common_idx]
                    my = my.loc[common_idx]
                    min_d = common_idx.min().to_pydatetime()
                    max_d = common_idx.max().to_pydatetime()
                    default_start = max(min_d, (pd.Timestamp(max_d) - pd.DateOffset(years=5)).to_pydatetime())
                    dates = st.slider("📅 Time filter:", min_value=min_d, max_value=max_d,
                                      value=(default_start, max_d), format="YYYY-MM", key="cv_slider")
                    mx_slice = mx.loc[dates[0]:dates[1]]
                    my_slice = my.loc[dates[0]:dates[1]]

                    xfmt = DATABASES[xdb]["metrics"][xmet].get("fmt", ".2f")
                    yfmt = DATABASES[ydb]["metrics"][ymet].get("fmt", ".2f")

                    fig_dual = go.Figure()
                    for i, country in enumerate(cv_countries):
                        color = TENAC_COLORS[i % len(TENAC_COLORS)]
                        if country in mx_slice.columns:
                            fig_dual.add_trace(go.Scatter(
                                x=mx_slice.index, y=mx_slice[country],
                                name=f"{country} · {xmet}",
                                line=dict(color=color, width=2),
                                yaxis="y1",
                                hovertemplate=f"{country} (X): %{{y:{xfmt}}}<extra></extra>"
                            ))
                        if country in my_slice.columns:
                            fig_dual.add_trace(go.Scatter(
                                x=my_slice.index, y=my_slice[country],
                                name=f"{country} · {ymet}",
                                line=dict(color=color, width=2, dash="dash"),
                                yaxis="y2",
                                hovertemplate=f"{country} (Y): %{{y:{yfmt}}}<extra></extra>"
                            ))

                    fig_dual.update_layout(
                        yaxis =dict(title=x_label, gridcolor="rgba(255,255,255,0.1)"),
                        yaxis2=dict(title=y_label, overlaying="y", side="right",
                                    gridcolor="rgba(255,255,255,0.0)"),
                        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                        hovermode="x unified",
                        xaxis_title=""
                    )
                    st.plotly_chart(fig_dual, use_container_width=True)
                    st.caption("Solid lines = Variable X (left axis) · Dashed lines = Variable Y (right axis) · "
                               "Low-frequency series forward-filled to monthly.")

    st.stop()

# ── IT TRACKER ────────────────────────────────────────────────────────────────
if view_mode == "🎯 IT Tracker":
    st.markdown("### 🎯 Inflation Target Tracker")
    st.caption("Deviation of latest CPI YoY from the center of each country's inflation target")

    def _hex_to_rgba(hex_color, alpha=0.15):
        r, g, b = int(hex_color[1:3], 16), int(hex_color[3:5], 16), int(hex_color[5:7], 16)
        return f"rgba({r},{g},{b},{alpha})"

    try:
        df_it_targets = load_it_targets(IT_POLITICS_PATH)
        cpi_route_it = os.path.join(DB_BASE_PATH, "IMF/IMF_CPI_Global_iData.xlsx").replace("\\", "/")
        df_it_dev = load_it_deviation(cpi_route_it, IT_POLITICS_PATH, iso_dicts["ISO3"])

        df_cpi_it = load_cpi("YoY", iso_dicts["ISO3"])
    except Exception as e:
        st.error(f"Error loading IT data: {e}")
        st.stop()

    tab_bar_dev, tab_band = st.tabs(["📊 Deviation Bar", "📈 vs Target Band"])

    with tab_bar_dev:
        rows_dev = []
        for country in df_it_dev.columns:
            series = df_it_dev[country].dropna()
            if series.empty:
                continue
            iso3 = next((k for k, v in iso_dicts["ISO3"].items() if v == country), None)
            if iso3 is None or iso3 not in df_it_targets.index:
                continue
            target = df_it_targets.loc[iso3]
            last_dev = series.iloc[-1]
            last_date = series.index[-1]
            cpi_series = df_cpi_it[country].dropna() if country in df_cpi_it.columns else pd.Series(dtype=float)
            cpi_val = cpi_series.iloc[-1] if not cpi_series.empty else None
            if cpi_val is not None and pd.notna(target["Techo"]) and cpi_val > target["Techo"]:
                status = "Above"
            elif cpi_val is not None and pd.notna(target["Piso"]) and cpi_val < target["Piso"]:
                status = "Below"
            else:
                status = "Within"
            rows_dev.append({
                "Country": country, "ISO3": iso3,
                "CPI YoY": cpi_val, "Centro": target["Centro"],
                "Piso": target["Piso"], "Techo": target["Techo"],
                "Tipo": target["Tipo"], "Deviation": last_dev,
                "Date": last_date.strftime("%b %Y"), "Status": status,
            })

        if not rows_dev:
            st.warning("No IT deviation data available.")
        else:
            df_bar_it = pd.DataFrame(rows_dev).sort_values("Deviation", ascending=True)
            colors_it = ["#ED483F" if s == "Above" else ("#3245B9" if s == "Below" else "#6BBC88")
                         for s in df_bar_it["Status"]]
            fig_dev = go.Figure(go.Bar(
                x=df_bar_it["Deviation"],
                y=df_bar_it["Country"],
                orientation="h",
                marker_color=colors_it,
                customdata=df_bar_it[["CPI YoY", "Centro", "Piso", "Techo", "Date", "Tipo"]].values,
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    "Deviation: %{x:.1f} pp<br>"
                    "CPI YoY: %{customdata[0]:.1f}%<br>"
                    "Target: %{customdata[2]:.1f}%–%{customdata[3]:.1f}% (center %{customdata[1]:.1f}%)<br>"
                    "Type: %{customdata[5]}<br>"
                    "Date: %{customdata[4]}"
                    "<extra></extra>"
                )
            ))
            fig_dev.add_vline(x=0, line=dict(color="white", width=1.5, dash="dash"))
            fig_dev.update_layout(
                xaxis_title="Deviation from IT Center (pp)",
                yaxis_title="",
                height=max(400, len(df_bar_it) * 28),
            )
            fig_dev.update_xaxes(gridcolor="rgba(255,255,255,0.1)")
            st.plotly_chart(fig_dev, use_container_width=True)
            st.caption("🔴 Above ceiling · 🔵 Below floor · 🟢 Within band")

    with tab_band:
        it_countries_list = sorted(df_it_dev.columns.tolist(), key=str.casefold)
        it_sc_key = "it_band_countries"
        if it_sc_key in st.session_state:
            st.session_state[it_sc_key] = [c for c in st.session_state[it_sc_key] if c in it_countries_list]
        sel_it = st.multiselect("Select countries:", options=it_countries_list, key=it_sc_key)

        if not sel_it:
            st.warning("👈 Select at least one country.")
        else:
            df_cpi_sel = df_cpi_it[[c for c in sel_it if c in df_cpi_it.columns]].dropna(how="all")
            if df_cpi_sel.empty:
                st.warning("No CPI data available for selected countries.")
            else:
                min_d = df_cpi_sel.index.min().to_pydatetime()
                max_d = df_cpi_sel.index.max().to_pydatetime()
                default_start = max(min_d, (pd.Timestamp(max_d) - pd.DateOffset(years=5)).to_pydatetime())
                dates_it = st.slider("📅 Time filter:", min_value=min_d, max_value=max_d,
                                     value=(default_start, max_d), format="YYYY-MM", key="it_slider")
                fig_band = go.Figure()
                for i, country in enumerate(sel_it):
                    iso3 = next((k for k, v in iso_dicts["ISO3"].items() if v == country), None)
                    if iso3 is None or iso3 not in df_it_targets.index:
                        continue
                    target = df_it_targets.loc[iso3]
                    color = TENAC_COLORS[i % len(TENAC_COLORS)]
                    if country not in df_cpi_it.columns:
                        continue
                    s_cpi = df_cpi_it[country].dropna()
                    s_cpi = s_cpi.loc[dates_it[0]:dates_it[1]]
                    if s_cpi.empty:
                        continue
                    if pd.notna(target["Piso"]) and pd.notna(target["Techo"]):
                        fig_band.add_trace(go.Scatter(
                            x=s_cpi.index.tolist() + s_cpi.index.tolist()[::-1],
                            y=[target["Techo"]] * len(s_cpi) + [target["Piso"]] * len(s_cpi),
                            fill="toself",
                            fillcolor=_hex_to_rgba(color, 0.15),
                            line=dict(color="rgba(0,0,0,0)"),
                            showlegend=False, hoverinfo="skip",
                        ))
                    if pd.notna(target["Centro"]):
                        fig_band.add_trace(go.Scatter(
                            x=s_cpi.index, y=[target["Centro"]] * len(s_cpi),
                            mode="lines", line=dict(color=color, width=1, dash="dot"),
                            showlegend=False, hoverinfo="skip",
                        ))
                    fig_band.add_trace(go.Scatter(
                        x=s_cpi.index, y=s_cpi.values,
                        mode="lines", name=country,
                        line=dict(color=color, width=2),
                        hovertemplate=f"{country} CPI YoY: %{{y:.1f}}%<extra></extra>",
                    ))
                fig_band.update_layout(
                    xaxis_title="", yaxis_title="CPI YoY (%)",
                    hovermode="x unified",
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                )
                fig_band.update_yaxes(gridcolor="rgba(255,255,255,0.1)", rangemode="tozero")
                st.plotly_chart(fig_band, use_container_width=True)
                st.caption("Solid line = CPI YoY · Dotted line = IT center · Shaded area = target band")

    st.stop()

# ── VARIABLE VIEW ─────────────────────────────────────────────────────────────
st.sidebar.header("⚙️ Data Controls")

selected_category = st.sidebar.selectbox("1️⃣ Select Category:", list(CATEGORY_GROUPS.keys()))
selected_db = st.sidebar.selectbox("2️⃣ Select Database:", CATEGORY_GROUPS[selected_category])
db_config   = DATABASES[selected_db]
file_route  = os.path.join(DB_BASE_PATH, db_config["file"]).replace("\\", "/")
iso_format  = db_config["iso_format"]
loader      = db_config.get("loader", "default")
friendly_metric = st.sidebar.selectbox("3️⃣ Select Metric:", list(db_config["metrics"].keys()))
m_cfg = db_config["metrics"][friendly_metric]
metric_loader = m_cfg.get("loader", loader)

# --- Dispatch to the right loader ---
try:
    if loader == "yahoo_fx":
        df = transform_bbg_fx(load_yahoo_fx_raw(file_route), iso_dicts[iso_format], m_cfg["calc"])
    elif loader == "bbg_fx":
        df = transform_bbg_fx(load_bbg_indicator_raw(file_route, "FX"), iso_dicts[iso_format], m_cfg["calc"])
    elif loader == "bbg_lc10y":
        df = load_bbg_indicator_raw(file_route, "LC10y").rename(columns=iso_dicts[iso_format])
    elif loader == "bbg_ndf":
        df_ndf = load_bbg_indicator_raw(file_route, "NDF")
        _yahoo_fx_path = os.path.join(DB_BASE_PATH, "Yahoo", "Yahoo_Prices.xlsx").replace("\\", "/")
        df_fx  = load_yahoo_fx_raw(_yahoo_fx_path)
        common = [c for c in df_ndf.columns if c in df_fx.columns]
        df_fx_aligned = df_fx[common].reindex(df_ndf.index, method='ffill')
        df = ((df_ndf[common] / df_fx_aligned) - 1) * 100
        df = df.rename(columns=iso_dicts[iso_format])
    elif loader == "em_spreads":
        df = load_em_spreads(file_route, iso_dicts[iso_format])
    elif loader == "citi_cds":
        df = load_citi_cds(file_route, m_cfg["sheet"])
        if iso_dicts[iso_format]:
            df = df.rename(columns=iso_dicts[iso_format])
    elif loader == "embi":
        df = load_embi(file_route, m_cfg["sheet"], iso_dicts["ISO3"])
    elif metric_loader == "cpi":
        df = load_cpi(m_cfg["sheet"], iso_dicts["ISO3"])
    elif metric_loader == "it_deviation":
        df = load_it_deviation(file_route, IT_POLITICS_PATH, iso_dicts["ISO3"])
    elif metric_loader == "it_deviation_3m3m":
        df = load_it_deviation(file_route, IT_POLITICS_PATH, iso_dicts["ISO3"], cpi_sheet="3m3m")
    elif m_cfg["calc"] == "real_mpr":
        cpi_route = os.path.join(DB_BASE_PATH, "IMF/IMF_CPI_Global_iData.xlsx").replace("\\", "/")
        df = load_real_mpr(file_route, cpi_route, iso_dicts["ISO2"], iso_dicts["ISO3"])
    elif m_cfg["calc"] == "real_mpr_3m3m":
        cpi_route = os.path.join(DB_BASE_PATH, "IMF/IMF_CPI_Global_iData.xlsx").replace("\\", "/")
        df = load_real_mpr(file_route, cpi_route, iso_dicts["ISO2"], iso_dicts["ISO3"], cpi_sheet="3m3m")
    else:
        df = load_and_transform_data(
            file_route, m_cfg["sheet"], iso_dicts[iso_format],
            iso_format, m_cfg.get("calc"), MACRO_MONITOR_PATH,
            m_cfg.get("drop_projections", False)
        )
except Exception as e:
    st.error(f"❌ Could not load data for {selected_db}. Is the file in Dropbox?")
    st.stop()

st.markdown(f"### {selected_db} ➔ {friendly_metric}")
st.caption(f"Source: {db_config.get('source', '')}")

valid_names = set(iso_dicts[iso_format].values())
available_countries = sorted(
    [str(c) for c in df.columns if str(c) in valid_names],
    key=str.casefold
)

sc_key = f"ms_{selected_db}"
if sc_key in st.session_state:
    st.session_state[sc_key] = [c for c in st.session_state[sc_key] if c in available_countries]

st.sidebar.markdown("**⚡ Quick select group:**")
_avail_cats = [k for k in GROUP_CATEGORIES if GROUP_CATEGORIES[k]]
_grp_type = st.sidebar.radio("", _avail_cats, horizontal=True,
                              label_visibility="collapsed", key=f"grp_type_{selected_db}")
if _grp_type == "FX Regime":
    render_fx_regime_panel(iso_dicts["ISO3"])
fx_regime_note()
_grp_opts = ["—"] + [g for g in GROUP_CATEGORIES[_grp_type] if g in COUNTRY_GROUPS]
selected_group = st.sidebar.selectbox("", _grp_opts, label_visibility="collapsed", key=f"grp_{selected_db}")
col_add, col_clear = st.sidebar.columns(2)
if col_add.button("➕ Add", key=f"add_{selected_db}"):
    if selected_group != "—":
        names_to_add = _resolve_group(selected_group, iso_dicts["ISO3"], available_countries)
        current = list(st.session_state.get(sc_key, []))
        st.session_state[sc_key] = sorted(
            set(current) | set(names_to_add),
            key=str.casefold
        )
if col_clear.button("🗑️ Clear", key=f"clear_{selected_db}"):
    st.session_state[sc_key] = []

st.sidebar.markdown("**🎯 Filter by latest value:**")
col_dir, col_val = st.sidebar.columns([1, 1])
thr_dir = col_dir.selectbox("", ["above", "below"], key=f"tdir_{selected_db}", label_visibility="collapsed")
thr_val = col_val.number_input("", value=0.0, step=0.1, key=f"tval_{selected_db}", label_visibility="collapsed")
if st.sidebar.button("Apply threshold", key=f"tapply_{selected_db}"):
    last_vals = {c: col.dropna().iloc[-1] for c, col in df[available_countries].items() if not col.dropna().empty}
    if thr_dir == "above":
        matching = [c for c in available_countries if last_vals.get(c) is not None and last_vals[c] > thr_val]
    else:
        matching = [c for c in available_countries if last_vals.get(c) is not None and last_vals[c] < thr_val]
    current = list(st.session_state.get(sc_key, []))
    st.session_state[sc_key] = sorted(set(current) | set(matching), key=str.casefold)

selected_countries = st.sidebar.multiselect("4️⃣ Select countries:", options=available_countries, key=sc_key)

df_filtered = pd.DataFrame()
if selected_countries:
    df_plot = df[selected_countries].dropna(how='all')
    if not df_plot.empty:
        min_d = df_plot.index.min().to_pydatetime()
        max_d = df_plot.index.max().to_pydatetime()
        default_start = max(min_d, (pd.Timestamp(max_d) - pd.DateOffset(years=5)).to_pydatetime())
        dates = st.slider("📅 Time filter:", min_value=min_d, max_value=max_d, value=(default_start, max_d), format="YYYY-MM", key=f"slider_{selected_db}_{friendly_metric}")
        df_filtered = df_plot.loc[dates[0]:dates[1]]

val_fmt = m_cfg.get("fmt", ".2f")
tab_chart, tab_bar, tab_change, tab_table = st.tabs(["📈 Chart", "📊 Bar Chart", "📉 Change", "🧮 Data Table"])

with tab_chart:
    if not selected_countries:
        st.warning("👈 Please select at least one country.")
    elif df_filtered.empty:
        st.warning("No data for the selected range.")
    else:
        band_mode = st.radio(
            "Shade p10–p90:", ["Off", "Across selected countries", "Each country's history"],
            horizontal=True, key=f"band_{selected_db}_{friendly_metric}",
            help="Across selected countries: banda del p10 al p90 entre los paises elegidos en cada fecha "
                 "(dispersion del grupo). Each country's history: franja horizontal con el p10–p90 "
                 "de cada pais dentro del rango de fechas visible.")
        fig = px.line(df_filtered, x=df_filtered.index, y=df_filtered.columns,
                      color_discrete_sequence=TENAC_COLORS)
        fig.update_traces(hovertemplate=f"%{{fullData.name}}<br>%{{x}}: %{{y:{val_fmt}}}<extra></extra>")
        fig.update_layout(
            xaxis_title="", yaxis_title="",
            legend_title="Country",
            hovermode="closest",
            shapes=[dict(
                type='line', yref='y', y0=0, y1=0,
                xref='paper', x0=0, x1=1,
                line=dict(color="white", width=3, dash="dash")
            )]
        )
        fig.update_yaxes(gridcolor='rgba(255, 255, 255, 0.1)')
        if band_mode == "Across selected countries":
            # solo fechas con al menos 3 paises con dato; con menos el p10/p90 no significa nada
            _cs = df_filtered[df_filtered.notna().sum(axis=1) >= 3]
            if _cs.empty:
                st.info(" Need at least 3 countries with data on the same dates to draw the band.")
            else:
                _q10, _q90 = _cs.quantile(0.10, axis=1), _cs.quantile(0.90, axis=1)
                _band = [
                    go.Scatter(x=_q90.index, y=_q90.values, mode="lines", line=dict(width=0),
                               showlegend=False, name="p90",
                               hovertemplate=f"p90: %{{y:{val_fmt}}}<extra></extra>"),
                    go.Scatter(x=_q10.index, y=_q10.values, mode="lines", line=dict(width=0),
                               fill="tonexty", fillcolor="rgba(232,232,232,0.18)", name="p10–p90",
                               hovertemplate=f"p10: %{{y:{val_fmt}}}<extra></extra>"),
                ]
                fig.add_traces(_band)
                fig.data = fig.data[-2:] + fig.data[:-2]  # banda abajo de las lineas
        elif band_mode == "Each country's history":
            for _i, _c in enumerate(df_filtered.columns):
                _s = df_filtered[_c].dropna()
                if len(_s) < 5:
                    continue
                fig.add_hrect(y0=_s.quantile(0.10), y1=_s.quantile(0.90), line_width=0, layer="below",
                              fillcolor=_rgba(TENAC_COLORS[_i % len(TENAC_COLORS)], 0.2))
        st.plotly_chart(fig, use_container_width=True)

with tab_bar:
    if not selected_countries:
        st.warning("👈 Please select at least one country.")
    elif df_filtered.empty:
        st.warning("No data for the selected range.")
    else:
        last_values = df_filtered.apply(lambda col: col.dropna().iloc[-1] if not col.dropna().empty else None)
        last_values = last_values.dropna().sort_values(ascending=False)
        last_date = df_filtered.apply(lambda col: col.dropna().index[-1] if not col.dropna().empty else None)
        hover = [_fmt_period(last_date[c], df_filtered[c].dropna().index) for c in last_values.index]

        _hl_key = f"hl_bar_{selected_db}_{friendly_metric}"
        _ls_key = f"ls_bar_{selected_db}_{friendly_metric}"
        if _hl_key not in st.session_state:
            st.session_state[_hl_key] = set()
        if _ls_key not in st.session_state:
            st.session_state[_ls_key] = frozenset()

        _col_lbl, _col_clr = st.columns([3, 1])
        _show_labels = _col_lbl.checkbox("Show value labels", value=False,
                                         key=f"lbl_bar_{selected_db}_{friendly_metric}")
        if _col_clr.button("🗑️ Clear marks", key=f"clr_bar_{selected_db}_{friendly_metric}"):
            st.session_state[_hl_key] = set()
            st.session_state[_ls_key] = None

        _bar_colors = ["#F5A623" if c in st.session_state[_hl_key] else "#6BBC88"
                       for c in last_values.index]
        _text_vals = [f"{v:{val_fmt}}" for v in last_values.values] if _show_labels else None

        fig_bar = go.Figure(go.Bar(
            x=list(last_values.index),
            y=list(last_values.values),
            marker_color=_bar_colors,
            customdata=[[h] for h in hover],
            text=_text_vals,
            textposition="outside" if _show_labels else None,
            textfont=dict(size=13),
        ))
        fig_bar.update_traces(hovertemplate=f"%{{x}}<br>%{{y:{val_fmt}}}<br>%{{customdata[0]}}<extra></extra>")
        fig_bar.update_layout(xaxis_title="", yaxis_title="")
        fig_bar.update_yaxes(gridcolor='rgba(255, 255, 255, 0.1)')
        _ev_bar = st.plotly_chart(fig_bar, use_container_width=True, on_select="rerun",
                                  key=f"bc_{selected_db}_{friendly_metric}")

        try:
            _pts = _ev_bar.selection.points or []
        except (AttributeError, TypeError):
            _pts = []
        _cur_sel = frozenset(p.get("x") for p in _pts if p.get("x"))
        _last_sel = st.session_state[_ls_key]
        if _last_sel is None:
            st.session_state[_ls_key] = _cur_sel
        elif _cur_sel != _last_sel:
            for _c in (_cur_sel - _last_sel):
                if _c in st.session_state[_hl_key]:
                    st.session_state[_hl_key].discard(_c)
                else:
                    st.session_state[_hl_key].add(_c)
            st.session_state[_ls_key] = _cur_sel
            st.rerun()

with tab_change:
    if not selected_countries:
        st.warning("👈 Please select at least one country.")
    else:
        df_all = df[selected_countries].dropna(how="all")
        if df_all.empty:
            st.warning("No data available.")
        else:
            min_d = df_all.index.min().date()
            max_d = df_all.index.max().date()
            default_base = df_all.index.max().replace(month=1, day=1).date()
            base_date = st.date_input(
                "Base date:",
                value=default_base,
                min_value=min_d,
                max_value=max_d,
                key=f"chdate_{selected_db}_{friendly_metric}"
            )
            base_ts      = pd.Timestamp(base_date)
            change_type  = m_cfg.get("change", "abs")

            changes = {}
            for country in selected_countries:
                col  = df_all[country].dropna()
                if col.empty:
                    continue
                past = col[col.index <= base_ts]
                if past.empty:
                    continue
                base_val    = past.iloc[-1]
                current_val = col.iloc[-1]
                if change_type == "rel":
                    changes[country] = (current_val / base_val - 1) * 100 if base_val != 0 else None
                else:
                    changes[country] = current_val - base_val

            valid = {k: v for k, v in changes.items() if v is not None}
            if not valid:
                st.warning("No data available for the selected base date.")
            else:
                s      = pd.Series(valid).sort_values(ascending=False)
                colors = ["#6BBC88" if v >= 0 else "#ED483F" for v in s.values]
                y_label = "% change" if change_type == "rel" else friendly_metric

                _hl_ch_key = f"hl_ch_{selected_db}_{friendly_metric}"
                _ls_ch_key = f"ls_ch_{selected_db}_{friendly_metric}"
                if _hl_ch_key not in st.session_state:
                    st.session_state[_hl_ch_key] = set()
                if _ls_ch_key not in st.session_state:
                    st.session_state[_ls_ch_key] = frozenset()

                _col_lbl_ch, _col_clr_ch = st.columns([3, 1])
                _show_labels_ch = _col_lbl_ch.checkbox(
                    "Show value labels", value=False,
                    key=f"lbl_ch_{selected_db}_{friendly_metric}"
                )
                if _col_clr_ch.button("🗑️ Clear marks", key=f"clr_ch_{selected_db}_{friendly_metric}"):
                    st.session_state[_hl_ch_key] = set()
                    st.session_state[_ls_ch_key] = None

                _final_colors_ch = [
                    "#F5A623" if c in st.session_state[_hl_ch_key] else col
                    for c, col in zip(s.index, colors)
                ]
                _text_ch = [f"{v:{val_fmt}}" for v in s.values] if _show_labels_ch else None

                fig_ch = go.Figure(go.Bar(
                    x=list(s.index),
                    y=list(s.values),
                    marker_color=_final_colors_ch,
                    text=_text_ch,
                    textposition="outside" if _show_labels_ch else None,
                    textfont=dict(size=13),
                ))
                fig_ch.update_traces(hovertemplate=f"%{{x}}<br>%{{y:{val_fmt}}}<extra></extra>")
                fig_ch.update_layout(xaxis_title="", yaxis_title=y_label)
                fig_ch.update_yaxes(gridcolor="rgba(255,255,255,0.1)")
                fig_ch.add_hline(y=0, line=dict(color="white", width=1.5, dash="dash"))
                _ev_ch = st.plotly_chart(fig_ch, use_container_width=True, on_select="rerun",
                                         key=f"cc_{selected_db}_{friendly_metric}")
                st.caption(f"Change from {base_date.strftime('%d %b %Y')} to latest available value per country")

                try:
                    _pts_ch = _ev_ch.selection.points or []
                except (AttributeError, TypeError):
                    _pts_ch = []
                _cur_sel_ch = frozenset(p.get("x") for p in _pts_ch if p.get("x"))
                _last_sel_ch = st.session_state[_ls_ch_key]
                if _last_sel_ch is None:
                    st.session_state[_ls_ch_key] = _cur_sel_ch
                elif _cur_sel_ch != _last_sel_ch:
                    for _c in (_cur_sel_ch - _last_sel_ch):
                        if _c in st.session_state[_hl_ch_key]:
                            st.session_state[_hl_ch_key].discard(_c)
                        else:
                            st.session_state[_hl_ch_key].add(_c)
                    st.session_state[_ls_ch_key] = _cur_sel_ch
                    st.rerun()

with tab_table:
    display_df = df_filtered if not df_filtered.empty else (df[selected_countries] if selected_countries else df)
    st.dataframe(display_df, use_container_width=True)

st.divider()
if len(selected_countries) == 2 and not df_filtered.empty:
    country_a, country_b = selected_countries[0], selected_countries[1]
    spread = df_filtered[country_a] - df_filtered[country_b]
    spread.name = f"{country_a} − {country_b}"
    st.markdown(f"#### Spread: {country_a} − {country_b}")
    _band_sp = st.checkbox("Shade p10–p90 of the spread", value=False,
                           key=f"band_sp_{selected_db}_{friendly_metric}")
    fig_spread = px.line(spread, x=spread.index, y=spread.name,
                         color_discrete_sequence=TENAC_COLORS)
    fig_spread.update_layout(
        xaxis_title="", yaxis_title="",
        showlegend=False,
        hovermode="x unified",
        shapes=[dict(
            type='line', yref='y', y0=0, y1=0,
            xref='paper', x0=0, x1=1,
            line=dict(color="white", width=3, dash="dash")
        )]
    )
    fig_spread.update_yaxes(gridcolor='rgba(255, 255, 255, 0.1)')
    _sp = spread.dropna()
    if _band_sp and len(_sp) >= 5:
        fig_spread.add_hrect(y0=_sp.quantile(0.10), y1=_sp.quantile(0.90), line_width=0, layer="below",
                             fillcolor=_rgba(TENAC_COLORS[0], 0.15),
                             annotation_text="p10–p90", annotation_position="top left")
    st.plotly_chart(fig_spread, use_container_width=True)
elif len(selected_countries) != 2 and selected_countries:

    st.caption("📌 Select exactly 2 countries to see the spread.")

