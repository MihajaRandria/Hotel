"""
app.py - Point d'entrée principal de l'application de gestion hôtelière
Gère l'authentification, la navigation, le mode nuit et les vues multi-pages.
Refactorisé avec Bootstrap 5.3 + Bootstrap Icons + Design System.
"""

from __future__ import annotations

import logging
import os
import threading
import webbrowser
from typing import Any

import dash
import dash_bootstrap_components as dbc
from dash import Input, Output, State, dcc, html
from flask import send_from_directory

# ===================== LOGGING & CONFIGURATION =====================

LOGS_DIR = os.environ.get(
    "HOTEL_LOGS_DIR",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs"),
)
os.makedirs(LOGS_DIR, exist_ok=True)

log_level_name = os.environ.get("LOG_LEVEL", "WARNING").upper()
log_level = getattr(logging, log_level_name, logging.WARNING)

logging.basicConfig(
    level=log_level,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOGS_DIR, "app.log"), encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# Initialiser la base de données AVANT le lancement de Dash
import db
db.ensure_db()

import credentials

# ===================== HELPER: Bootstrap Icon =====================

def bi(icon_name: str, size: int = 16, **kwargs: Any) -> html.I:
    """Retourne un élément <i> avec une icône Bootstrap Icons."""
    style = kwargs.pop("style", {})
    style["fontSize"] = f"{size}px"
    return html.I(
        className=f"bi bi-{icon_name}",
        style=style,
        **{"aria-hidden": "true"},
        **kwargs,
    )


# ===================== APPLICATION DASH =====================

app = dash.Dash(
    __name__,
    use_pages=True,
    pages_folder="pages",
    external_stylesheets=[
        dbc.themes.FLATLY,
    ],
    suppress_callback_exceptions=True,
    prevent_initial_callbacks="initial_duplicate",
    title="Hotel App - Gestion Hôtelière",
)

app.config.suppress_callback_exceptions = True
server = app.server  # Instance Flask pour Gunicorn/uWSGI
server.secret_key = os.environ.get("SECRET_KEY", "hotel-app-secret-key-change-in-production")


# ===================== INDEX HTML TEMPLATE =====================

app.index_string = """
<!DOCTYPE html>
<html lang="fr">
<head>
    {%metas%}
    <title>Hotel App - Gestion Hôtelière</title>
    {%favicon%}
    {%css%}
    <!-- Google Fonts: DM Sans + JetBrains Mono -->
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <!-- Bootstrap 5.3 CSS -->
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <!-- Bootstrap Icons 1.11 -->
    <link href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css" rel="stylesheet">
    <!-- Dash auto-serves files from assets/ -->
</head>
<body>
    {%app_entry%}
    <footer>
        {%config%}
        {%scripts%}
        {%renderer%}
    </footer>
    <!-- Bootstrap 5.3 JS Bundle (sans jQuery) -->
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>
"""


# ===================== LAYOUTS =====================

def _login_layout() -> html.Div:
    """Page de connexion."""
    return html.Div(className="login-container", children=[
        dbc.Card(className="login-card", children=[
            html.Div(className="login-header", children=[
                bi("building", 48, style={"marginBottom": "10px", "color": "#fff"}),
                html.H3("Hotel App"),
                html.P("Application de Gestion Hôtelière"),
            ]),
            html.Div(className="login-body", children=[
                dbc.Alert(
                    [bi("info-circle-fill", 14), " Identifiants par défaut : admin/admin ou guest/guest"],
                    color="info",
                    className="mb-3",
                    style={"fontSize": "0.85rem"},
                ),
                dbc.Form([
                    dbc.Row([
                        dbc.Col([
                            html.Label("Nom d'utilisateur", className="fw-bold mb-1", htmlFor="login-username"),
                            dbc.Input(
                                id="login-username",
                                type="text",
                                placeholder="Entrez votre identifiant",
                                autoFocus=True,
                            ),
                        ], width=12),
                    ], className="mb-3"),
                    dbc.Row([
                        dbc.Col([
                            html.Label("Mot de passe", className="fw-bold mb-1", htmlFor="login-password"),
                            dbc.Input(
                                id="login-password",
                                type="password",
                                placeholder="Entrez votre mot de passe",
                            ),
                        ], width=12),
                    ], className="mb-3"),
                    dbc.Row([
                        dbc.Col([
                            dbc.Button(
                                [bi("box-arrow-in-right", 16), " Se connecter"],
                                id="btn-login",
                                color="primary",
                                className="w-100 btn-action-primary",
                            ),
                        ], width=12),
                    ]),
                    html.Div(id="login-error", className="text-danger mt-2", style={"fontSize": "0.9rem"}),
                ]),
            ]),
        ]),
    ])


def _app_layout() -> html.Div:
    """Layout principal de l'application (post-login)."""
    return html.Div([
        # Stores pour l'état de session et synchronisation
        dcc.Store(id="auth-store", storage_type="session"),
        dcc.Store(id="dark-mode-store", storage_type="local", data=False),
        dcc.Store(id="global-date-range", storage_type="session"),
        dcc.Store(id="global-refresh", storage_type="session", data=""),

        # Page de login (affichée par défaut)
        html.Div(id="login-page", children=_login_layout()),

        # Application protégée
        html.Div(id="app-container", style={"display": "none"}, children=[
            # Sidebar
            html.Nav(className="sidebar", id="sidebar", children=[
                html.Div(className="sidebar-brand", children=[
                    bi("building", 28, style={"marginRight": "10px", "color": "#0d6efd"}),
                    html.H5("Hotel App"),
                ]),
                html.Div(className="nav flex-column", style={"marginTop": "10px"}, children=[
                    dcc.Link(
                        href="/",
                        className="nav-link",
                        id="nav-dashboard",
                        children=[
                            bi("grid-1x2", 18),
                            "Tableau de bord",
                        ],
                    ),
                    dcc.Link(
                        href="/actions",
                        className="nav-link",
                        id="nav-actions",
                        children=[
                            bi("bell", 18),
                            "Réception",
                            html.Span(id="badge-arrivees", className="badge-arrivees", style={"display": "none"}),
                            html.Span(id="badge-departs", className="badge-departs", style={"display": "none"}),
                        ],
                    ),
                    dcc.Link(
                        href="/operations",
                        className="nav-link",
                        id="nav-operations",
                        children=[
                            bi("table", 18),
                            "Tableau",
                        ],
                    ),
                    dcc.Link(
                        href="/administration",
                        className="nav-link",
                        id="nav-administration",
                        children=[
                            bi("gear", 18),
                            "Administration",
                        ],
                    ),
                ]),
            ]),

            # Header / Topbar
            html.Header(className="app-header", children=[
                html.Div(className="d-flex align-items-center gap-3", children=[
                    dbc.Button(
                        [bi("list", 20)],
                        id="btn-toggle-sidebar",
                        color="light",
                        size="sm",
                        className="d-lg-none",
                        style={"border": "none", "padding": "4px 8px"},
                    ),
                    html.Span(id="header-page-title", className="fw-semibold", style={"color": "var(--color-sidebar)"}),
                ]),
                html.Div(className="d-flex align-items-center gap-3", children=[
                    # Recherche globale
                    html.Div(className="global-search d-none d-md-block", children=[
                        bi("search", 14, style={"zIndex": "2"}),
                        dcc.Input(
                            id="global-search-input",
                            type="text",
                            placeholder="Rechercher chambre, client, CIN...",
                            className="form-control",
                        ),
                        html.Div(id="global-search-results", className="global-search-results"),
                    ]),
                    # Mode sombre
                    html.Div(className="d-flex align-items-center gap-2", children=[
                        bi("sun", 16, style={"color": "#fd7e14"}),
                        dbc.Switch(
                            id="dark-mode-toggle",
                            value=False,
                            style={"margin": 0},
                        ),
                        bi("moon", 16, style={"color": "#6c757d"}),
                    ]),
                    # Utilisateur connecté
                    html.Span(id="header-username", className="fw-semibold", style={"color": "var(--color-sidebar)", "fontSize": "0.9rem"}),
                    # Déconnexion
                    dbc.Button(
                        [bi("box-arrow-right", 16), " Déconnexion"],
                        id="btn-logout",
                        color="outline-danger",
                        size="sm",
                        style={"borderRadius": "var(--radius-btn)"},
                    ),
                ]),
            ]),

            # Contenu des pages
            html.Main(className="main-content", children=[
                dash.page_container,
            ]),
        ]),

        # Toast notifications
        html.Div(id="toast-container", className="toast-container"),
        dbc.Toast(
            id="global-toast",
            is_open=False,
            duration=4000,
            style={"position": "fixed", "top": 80, "right": 20, "width": 350, "zIndex": 1080},
        ),

        # Intervalle de rafraîchissement des badges
        dcc.Interval(id="badge-refresh-interval", interval=60000, n_intervals=0),
    ])


app.layout = _app_layout


# ===================== CALLBACKS D'AUTHENTIFICATION =====================

@app.callback(
    [
        Output("auth-store", "data"),
        Output("login-page", "style"),
        Output("app-container", "style"),
        Output("login-error", "children"),
    ],
    [Input("btn-login", "n_clicks")],
    [
        State("login-username", "value"),
        State("login-password", "value"),
        State("auth-store", "data"),
    ],
    prevent_initial_call=True,
)
def login_callback(n_clicks: int | None, username: str | None, password: str | None, auth_data: Any) -> tuple[Any, ...]:
    """Gère la connexion utilisateur."""
    if not n_clicks:
        return dash.no_update, dash.no_update, dash.no_update, dash.no_update

    if not username or not password:
        return dash.no_update, dash.no_update, dash.no_update, "Veuillez remplir tous les champs."

    user = credentials.validate_credentials(username.strip(), password)
    if user:
        return (
            user,
            {"display": "none"},
            {"display": "block"},
            "",
        )
    else:
        logger.warning("Échec de connexion : %s", username)
        return dash.no_update, dash.no_update, dash.no_update, "Identifiants incorrects."


@app.callback(
    [
        Output("auth-store", "data", allow_duplicate=True),
        Output("login-page", "style", allow_duplicate=True),
        Output("app-container", "style", allow_duplicate=True),
        Output("login-username", "value"),
        Output("login-password", "value"),
    ],
    [Input("btn-logout", "n_clicks")],
    [State("auth-store", "data")],
    prevent_initial_call=True,
)
def logout_callback(n_clicks: int | None, auth_data: Any) -> tuple[Any, ...]:
    """Gère la déconnexion."""
    if not n_clicks:
        return dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update

    return None, {"display": "block"}, {"display": "none"}, "", ""


@app.callback(
    Output("header-username", "children"),
    [Input("auth-store", "data")],
)
def update_header_username(auth_data: dict[str, Any] | None) -> str:
    """Affiche le nom d'utilisateur dans le header."""
    if auth_data and auth_data.get("authenticated"):
        return auth_data.get("display_name", "Utilisateur")
    return ""


# ===================== CALLBACKS NAVIGATION =====================

@app.callback(
    [
        Output("nav-dashboard", "className"),
        Output("nav-actions", "className"),
        Output("nav-operations", "className"),
        Output("nav-administration", "className"),
        Output("header-page-title", "children"),
    ],
    [Input("_pages_location", "pathname")],
)
def update_active_nav(pathname: str) -> tuple[str, str, str, str, str]:
    """Met à jour le lien actif dans la sidebar et le titre du header."""
    active = "nav-link active"
    inactive = "nav-link"

    titles = {
        "/": "Tableau de bord",
        "/actions": "Réception",
        "/operations": "Tableau",
        "/administration": "Administration",
    }

    title = titles.get(pathname, "Hotel App")

    return (
        active if pathname == "/" else inactive,
        active if pathname == "/actions" else inactive,
        active if pathname == "/operations" else inactive,
        active if pathname == "/administration" else inactive,
        title,
    )


# ===================== BADGES DE NOTIFICATION =====================

@app.callback(
    [
        Output("badge-arrivees", "children"),
        Output("badge-arrivees", "style"),
        Output("badge-departs", "children"),
        Output("badge-departs", "style"),
    ],
    [
        Input("badge-refresh-interval", "n_intervals"),
        Input("auth-store", "data"),
    ],
)
def update_notification_badges(n_intervals: int, auth_data: dict[str, Any] | None) -> tuple[str, dict[str, str], str, dict[str, str]]:
    """Met à jour les badges de notification dans la sidebar."""
    try:
        if not auth_data or not auth_data.get("authenticated"):
            return "", {"display": "none"}, "", {"display": "none"}

        arrivees = db.get_arrivees_today()
        departs = db.get_departs_today()

        nb_arr = len(arrivees)
        nb_dep = len(departs)

        arr_style = {"display": "inline"} if nb_arr > 0 else {"display": "none"}
        dep_style = {"display": "inline"} if nb_dep > 0 else {"display": "none"}

        return str(nb_arr), arr_style, str(nb_dep), dep_style
    except Exception as e:
        logger.error("Erreur badges : %s", e)
        return "", {"display": "none"}, "", {"display": "none"}


# ===================== MODE NUIT (DARK MODE) =====================

app.clientside_callback(
    """
    function(toggleValue, storedValue) {
        var isDark;
        if (window._darkModeInitialized) {
            isDark = toggleValue;
        } else {
            isDark = storedValue !== null ? storedValue : false;
            window._darkModeInitialized = true;
        }

        if (isDark) {
            document.documentElement.classList.add('dark-mode');
            document.body.classList.add('dark-mode');
        } else {
            document.documentElement.classList.remove('dark-mode');
            document.body.classList.remove('dark-mode');
        }
        return isDark;
    }
    """,
    Output("dark-mode-store", "data"),
    [Input("dark-mode-toggle", "value")],
    [State("dark-mode-store", "data")],
)


# ===================== TOAST GLOBAL =====================

@app.callback(
    [
        Output("global-toast", "is_open"),
        Output("global-toast", "children"),
        Output("global-toast", "header"),
        Output("global-toast", "icon"),
    ],
    [Input("auth-store", "data")],
    prevent_initial_call=True,
)
def show_login_toast(auth_data: dict[str, Any] | None) -> tuple[Any, ...]:
    """Affiche un toast après connexion."""
    if auth_data and auth_data.get("authenticated"):
        name = auth_data.get("display_name", "")
        return True, f"Bienvenue, {name} !", "Connexion réussie", "success"
    return dash.no_update, dash.no_update, dash.no_update, dash.no_update


# ===================== INITIALISATION AUTH =====================

@app.callback(
    [
        Output("login-page", "style", allow_duplicate=True),
        Output("app-container", "style", allow_duplicate=True),
    ],
    [Input("auth-store", "data")],
    prevent_initial_call=True,
)
def restore_session(auth_data: dict[str, Any] | None) -> tuple[dict[str, str], dict[str, str]]:
    """Restaure la session si l'utilisateur est déjà authentifié."""
    if auth_data and auth_data.get("authenticated"):
        return {"display": "none"}, {"display": "block"}
    return {"display": "block"}, {"display": "none"}


# ===================== ENDPOINT FLASK POUR DOWNLOAD =====================

@server.route("/download/<path:filename>")
def download_file(filename: str) -> Any:
    """Endpoint Flask pour le téléchargement de fichiers Excel exportés."""
    exports_dir = os.environ.get("HOTEL_EXPORTS_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "exports"))
    return send_from_directory(exports_dir, filename, as_attachment=True)


# ===================== LANCEMENT =====================

if __name__ == "__main__":
    PORT = int(os.environ.get("PORT", 8051))
    HOST = os.environ.get("HOST", "127.0.0.1")
    DEBUG = os.environ.get("DEBUG", "True").lower() in ("true", "1")
    URL = f"http://{HOST}:{PORT}"

    logger.info("Démarrage de l'application Hotel App sur %s", URL)

    if not DEBUG and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        threading.Timer(1.5, lambda: webbrowser.open(URL)).start()

    app.run(debug=DEBUG, host=HOST, port=PORT)
