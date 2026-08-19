"""
pages/dashboard.py - Tableau de bord de l'application de gestion hôtelière
Affiche les KPI, la matrice des chambres, les graphiques analytiques
et les tâches du jour (arrivées/départs).
Supporte le mode sombre pour tous les graphiques.
Refactorisé avec Bootstrap Icons et design system tokens.
"""

from __future__ import annotations

import dash
from dash import html, dcc, Input, Output, State, ALL, callback_context
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
import plotly.express as px
import sys
import os
import logging
from datetime import datetime, timedelta

# Ajout du répertoire parent pour accéder aux modules db et dashboard_db
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import db
import dashboard_db

logger = logging.getLogger(__name__)

# Enregistrement de la page Dash
dash.register_page(__name__, path="/", name="Tableau de bord")

# ===================== CONSTANTES =====================

# Couleurs par état de chambre (utilisé dans Plotly et inline styles)
COLORS = {
    "libre": "#198754",
    "occupee": "#dc3545",
    "reservee": "#fd7e14",
    "maintenance": "#6c757d",
    "nettoyage": "#0dcaf0",
}

# Labels français pour les états
ETAT_LABELS = {
    "libre": "Libre",
    "occupee": "Occupée",
    "reservee": "Réservée",
    "maintenance": "Maintenance",
    "nettoyage": "Nettoyage",
}

# Icônes Bootstrap pour les états
ETAT_ICONS = {
    "libre": "bi-door-open",
    "occupee": "bi-door-closed",
    "reservee": "bi-calendar2-check",
    "maintenance": "bi-tools",
    "nettoyage": "bi-stars",
}

# Couleurs KPI depuis le design system
KPI_COLORS = {
    "total": "#0d6efd",
    "occupees": "#dc3545",
    "reservees": "#fd7e14",
    "nettoyage": "#0dcaf0",
    "maintenance": "#6c757d",
}


# ===================== FONCTIONS UTILITAIRES =====================

def bi_icon(icon_name, size="16px", margin_right=None, color=None):
    """Retourne un élément html.I avec une icône Bootstrap.
    icon_name : nom de l'icône sans le préfixe 'bi bi-' (ex: 'door-open')."""
    style = {"fontSize": size}
    if margin_right is not None:
        style["marginRight"] = margin_right
    if color is not None:
        style["color"] = color
    return html.I(
        className=f"bi bi-{icon_name}",
        style=style,
        **{"aria-hidden": "true"},
    )


def format_ar(valeur):
    """Formate un montant en Ariary avec espaces comme séparateurs de milliers."""
    try:
        return f"{float(valeur):,.0f} Ar".replace(",", " ")
    except (ValueError, TypeError):
        return "0 Ar"


def format_ar_mono(valeur):
    """Formate un montant en Ariary avec la classe mono pour affichage."""
    return html.Span(format_ar(valeur), className="mono")


def format_date_fr(date_str):
    """Formate une date en format francais dd/mm/yyyy hh:mm:ss.
    Accepte les formats : YYYY-MM-DD, YYYY-MM-DD HH:MM:SS, ou vide.
    Si seul un date est fournie, l'heure est 00:00:00."""
    if not date_str:
        return ""
    try:
        if len(date_str) >= 19:
            dt = datetime.strptime(date_str[:19], "%Y-%m-%d %H:%M:%S")
            return dt.strftime("%d/%m/%Y %H:%M:%S")
        elif len(date_str) >= 10:
            dt = datetime.strptime(date_str[:10], "%Y-%m-%d")
            return dt.strftime("%d/%m/%Y 00:00:00")
        return date_str
    except (ValueError, TypeError):
        return str(date_str)


def get_dark_layout(dark_mode):
    """Retourne les paramètres de mise en page pour les graphiques selon le mode sombre."""
    if dark_mode:
        return {
            "paper_bgcolor": "#1e1e2e",
            "plot_bgcolor": "#1e1e2e",
            "font_color": "#cdd6f4",
            "grid_color": "rgba(205, 214, 244, 0.1)",
            "title_color": "#cdd6f4",
        }
    return {
        "paper_bgcolor": "#ffffff",
        "plot_bgcolor": "#ffffff",
        "font_color": "#2c3e50",
        "grid_color": "rgba(44, 62, 80, 0.1)",
        "title_color": "#2c3e50",
    }


def get_m1_range():
    """Retourne la plage de dates M-1 (mois précédent) au format YYYY-MM-DD.
    Du 1er jour du mois précédent au dernier jour du mois précédent."""
    today = datetime.today()
    first_day_current = today.replace(day=1)
    last_day_prev = first_day_current - timedelta(days=1)
    first_day_prev = last_day_prev.replace(day=1)
    return first_day_prev.strftime("%Y-%m-%d"), last_day_prev.strftime("%Y-%m-%d")


def get_m1_glissante_range():
    """Retourne la plage de dates M-1 glissante au format YYYY-MM-DD.
    M-1 glissante = aujourd'hui - 30 jours à aujourd'hui."""
    today = datetime.today()
    start = today - timedelta(days=30)
    return start.strftime("%Y-%m-%d"), today.strftime("%Y-%m-%d")


def parse_date_range(start_date, end_date):
    """Parse et valide les dates du sélecteur de période.
    Retourne (start_date_str, end_date_str) au format YYYY-MM-DD.
    Par défaut : M-1 glissante (aujourd'hui - 30 jours à aujourd'hui)."""
    try:
        if start_date and end_date:
            return start_date, end_date
        # Par défaut : M-1 glissante
        return get_m1_glissante_range()
    except Exception as e:
        logger.error("Erreur parse_date_range : %s", e)
        return get_m1_glissante_range()


def make_empty_figure(title, subtitle, dark_mode=False):
    """Crée une figure Plotly affichant un état vide avec titre et sous-titre."""
    dark = get_dark_layout(dark_mode)
    fig = go.Figure()
    fig.add_annotation(
        text=f"<b>{title}</b><br><span style='font-size:12px;opacity:0.6'>{subtitle}</span>",
        xref="paper", yref="paper",
        x=0.5, y=0.5, showarrow=False,
        font=dict(size=16, color=dark["font_color"]),
    )
    fig.update_layout(
        paper_bgcolor=dark["paper_bgcolor"],
        plot_bgcolor=dark["plot_bgcolor"],
        font_color=dark["font_color"],
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        margin=dict(l=20, r=20, t=20, b=20),
    )
    return fig


# ===================== MISE EN PAGE (LAYOUT) =====================

def layout(**kwargs):
    """Retourne la mise en page complète du tableau de bord.
    **kwargs est requis car Dash appelle layout() avec les paramètres URL."""

    # Dates par défaut : M-1 glissante (aujourd'hui - 30 jours à aujourd'hui)
    start_default, end_default = get_m1_glissante_range()

    return html.Div([
        # Stockage pour le déclencheur de rafraîchissement
        dcc.Store(id="dashboard-refresh", data=""),

        # ===================== EN-TÊTE =====================
        dbc.Container(fluid=True, children=[
            dbc.Row([
                dbc.Col([
                    html.Div([
                        bi_icon("grid-1x2", size="28px", margin_right="10px",
                                color="var(--color-primary)"),
                        html.H2("Tableau de bord", className="d-inline-block mb-0",
                                style={"fontWeight": "700",
                                       "color": "var(--color-sidebar)"}),
                    ], className="d-flex align-items-center"),
                ], width=12, md=6),

                # Sélecteur de période avec raccourcis
                dbc.Col([
                    dbc.Card([
                        dbc.CardBody([
                            dbc.Row([
                                dbc.Col([
                                    html.Small("Période", className="text-muted"),
                                    dcc.DatePickerRange(
                                        id="dashboard-date-range",
                                        start_date=start_default,
                                        end_date=end_default,
                                        display_format="DD/MM/YYYY",
                                        clearable=True,
                                        style={"fontSize": "13px"},
                                    ),
                                ], width=12, md=8),
                                dbc.Col([
                                    html.Small("Raccourcis", className="text-muted"),
                                    html.Div([
                                        dbc.Button("M-1", size="sm",
                                                   color="primary", className="me-1 mb-1",
                                                   id="btn-m1"),
                                        dbc.Button("M-1 Glissante", size="sm",
                                                   color="primary", className="me-1 mb-1",
                                                   id="btn-m1-glissante"),
                                        dbc.Button("Aujourd'hui", size="sm",
                                                   color="outline-primary", className="me-1 mb-1",
                                                   id="btn-today"),
                                        dbc.Button("Cette semaine", size="sm",
                                                   color="outline-primary", className="me-1 mb-1",
                                                   id="btn-this-week"),
                                        dbc.Button("Ce mois", size="sm",
                                                   color="outline-primary", className="mb-1",
                                                   id="btn-this-month"),
                                    ]),
                                ], width=12, md=4),
                            ], align="center"),
                        ]),
                    ]),
                ], width=12, md=6, className="mt-3 mt-md-0"),
            ], className="mb-4 mt-3", align="center"),

            # ===================== CARTES KPI =====================
            dbc.Row([
                # Total Chambres
                dbc.Col([
                    html.Div(id="kpi-total", className="kpi-card",
                             style={"backgroundColor": KPI_COLORS["total"]},
                             children=[
                                 html.I(className="bi bi-door-open kpi-icon",
                                        **{"aria-hidden": "true"}),
                                 html.Div("—", className="kpi-value"),
                                 html.Div("Total Chambres", className="kpi-label"),
                                 html.Span(className="kpi-trend",
                                           style={"display": "none"}),
                             ]),
                ], width=6, md=2, className="mb-3"),

                # Occupées
                dbc.Col([
                    html.Div(id="kpi-occupees", className="kpi-card",
                             style={"backgroundColor": KPI_COLORS["occupees"]},
                             children=[
                                 html.I(className="bi bi-door-closed kpi-icon",
                                        **{"aria-hidden": "true"}),
                                 html.Div("—", className="kpi-value"),
                                 html.Div("Occupées", className="kpi-label"),
                                 html.Span(className="kpi-trend",
                                           style={"display": "none"}),
                             ]),
                ], width=6, md=2, className="mb-3"),

                # Réservées
                dbc.Col([
                    html.Div(id="kpi-reservees", className="kpi-card",
                             style={"backgroundColor": KPI_COLORS["reservees"]},
                             children=[
                                 html.I(className="bi bi-calendar2-check kpi-icon",
                                        **{"aria-hidden": "true"}),
                                 html.Div("—", className="kpi-value"),
                                 html.Div("Réservées", className="kpi-label"),
                                 html.Span(className="kpi-trend",
                                           style={"display": "none"}),
                             ]),
                ], width=6, md=3, className="mb-3"),

                # Nettoyage
                dbc.Col([
                    html.Div(id="kpi-nettoyage", className="kpi-card",
                             style={"backgroundColor": KPI_COLORS["nettoyage"]},
                             children=[
                                 html.I(className="bi bi-stars kpi-icon",
                                        **{"aria-hidden": "true"}),
                                 html.Div("—", className="kpi-value"),
                                 html.Div("Nettoyage", className="kpi-label"),
                                 html.Span(className="kpi-trend",
                                           style={"display": "none"}),
                             ]),
                ], width=6, md=2, className="mb-3"),

                # Maintenance
                dbc.Col([
                    html.Div(id="kpi-maintenance", className="kpi-card",
                             style={"backgroundColor": KPI_COLORS["maintenance"]},
                             children=[
                                 html.I(className="bi bi-tools kpi-icon",
                                        **{"aria-hidden": "true"}),
                                 html.Div("—", className="kpi-value"),
                                 html.Div("Maintenance", className="kpi-label"),
                                 html.Span(className="kpi-trend",
                                           style={"display": "none"}),
                             ]),
                ], width=6, md=3, className="mb-3"),
            ]),

            # ===================== MATRICE DES CHAMBRES =====================
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardHeader([
                            html.Div([
                                bi_icon("grid-3x3-gap", size="20px",
                                        margin_right="8px",
                                        color="var(--color-primary)"),
                                html.Strong("Matrice des chambres"),
                            ], className="d-flex align-items-center"),
                        ]),
                        dbc.CardBody([
                            # Compteurs d'état au-dessus de la grille
                            html.Div(id="room-counters", className="mb-3"),
                            # Grille des chambres
                            html.Div(id="room-matrix-container"),
                        ]),
                    ]),
                ], width=12, className="mb-4"),
            ]),

            # ===================== GRAPHIQUES - LIGNE 1 =====================
            dbc.Row([
                # Barre empilée : répartition par état
                dbc.Col([
                    dbc.Card([
                        dbc.CardHeader([
                            html.Div([
                                bi_icon("bar-chart-steps", size="20px",
                                        margin_right="8px",
                                        color="var(--color-primary)"),
                                html.Strong("Répartition du temps par état"),
                            ], className="d-flex align-items-center"),
                        ]),
                        dbc.CardBody([
                            dcc.Graph(id="stacked-bar-chart",
                                      config={"displayModeBar": False},
                                      style={"height": "350px"}),
                        ]),
                    ]),
                ], width=12, lg=6, className="mb-4"),

                # Courbe : revenus + tendance occupation
                dbc.Col([
                    dbc.Card([
                        dbc.CardHeader([
                            html.Div([
                                bi_icon("graph-up", size="20px",
                                        margin_right="8px",
                                        color="var(--color-success)"),
                                html.Strong("Revenus & Tendance d'occupation"),
                            ], className="d-flex align-items-center"),
                        ]),
                        dbc.CardBody([
                            dcc.Graph(id="revenue-chart",
                                      config={"displayModeBar": False},
                                      style={"height": "350px"}),
                        ]),
                    ]),
                ], width=12, lg=6, className="mb-4"),
            ]),

            # ===================== GRAPHIQUES - LIGNE 2 =====================
            dbc.Row([
                # Revenus par chambre
                dbc.Col([
                    dbc.Card([
                        dbc.CardHeader([
                            html.Div([
                                bi_icon("cash-stack", size="20px",
                                        margin_right="8px",
                                        color="var(--color-warning)"),
                                html.Strong("Revenus par chambre"),
                            ], className="d-flex align-items-center"),
                        ]),
                        dbc.CardBody([
                            dcc.Graph(id="revenue-by-room-chart",
                                      config={"displayModeBar": False},
                                      style={"height": "350px"}),
                        ]),
                    ]),
                ], width=12, lg=6, className="mb-4"),

                # Clients par chambre
                dbc.Col([
                    dbc.Card([
                        dbc.CardHeader([
                            html.Div([
                                bi_icon("people", size="20px",
                                        margin_right="8px",
                                        color="var(--color-danger)"),
                                html.Strong("Clients par chambre"),
                            ], className="d-flex align-items-center"),
                        ]),
                        dbc.CardBody([
                            dcc.Graph(id="clients-by-room-chart",
                                      config={"displayModeBar": False},
                                      style={"height": "350px"}),
                        ]),
                    ]),
                ], width=12, lg=6, className="mb-4"),
            ]),

            # ===================== TÂCHES DU JOUR =====================
            dbc.Row([
                dbc.Col([
                    dbc.Card([
                        dbc.CardHeader([
                            html.Div([
                                bi_icon("clipboard-check", size="20px",
                                        margin_right="8px",
                                        color="var(--color-danger)"),
                                html.Strong("Tâches du jour"),
                                dbc.Badge(id="tasks-count-badge", color="danger",
                                          className="ms-2", children="0"),
                            ], className="d-flex align-items-center"),
                        ]),
                        dbc.CardBody([
                            html.Div(id="tasks-today-container"),
                        ]),
                    ]),
                ], width=12, className="mb-4"),
            ]),

        ]),

        # ===================== MODAL CHAMBRE =====================
        dbc.Modal([
            dbc.ModalHeader([
                bi_icon("door-open", size="22px", margin_right="8px",
                        color="var(--color-primary)"),
                html.Span(id="room-modal-title", children="Détails chambre"),
            ]),
            dbc.ModalBody(id="room-modal-body"),
            dbc.ModalFooter([
                html.Div(id="room-modal-actions", className="me-auto"),
                dbc.Button("Fermer", id="close-room-modal-btn",
                           color="secondary", className="ms-2"),
            ]),
        ], id="room-modal", is_open=False, size="lg",
            style={"borderRadius": "16px"}),

        # ===================== TOAST POUR NOTIFICATIONS =====================
        dbc.Toast(
            id="dashboard-toast",
            header="Notification",
            is_open=False,
            duration=4000,
            icon="primary",
            style={"position": "fixed", "top": 20, "right": 20,
                   "width": 350, "zIndex": 9999},
        ),

        # Interval pour rafraîchir les tâches du jour (toutes les 60 secondes)
        dcc.Interval(id="tasks-interval", interval=60000, n_intervals=0),
    ])


# ===================== CALLBACKS =====================

# ---------- 1. Raccourcis de date ----------

@dash.callback(
    Output("dashboard-date-range", "start_date",
           allow_duplicate=True),
    Output("dashboard-date-range", "end_date",
           allow_duplicate=True),
    Input("btn-m1", "n_clicks"),
    Input("btn-m1-glissante", "n_clicks"),
    Input("btn-today", "n_clicks"),
    Input("btn-this-week", "n_clicks"),
    Input("btn-this-month", "n_clicks"),
    prevent_initial_call=True,
)
def update_date_shortcuts(m1_clicks, m1_glissante_clicks, today_clicks, week_clicks, month_clicks):
    """Met à jour les dates selon le raccourci sélectionné."""
    try:
        triggered = callback_context.triggered[0]["prop_id"]
        today = datetime.today()

        if triggered == "btn-m1.n_clicks":
            # M-1 (mois précédent complet)
            start, end = get_m1_range()
            return start, end
        elif triggered == "btn-m1-glissante.n_clicks":
            # M-1 Glissante (aujourd'hui - 30 jours à aujourd'hui)
            start, end = get_m1_glissante_range()
            return start, end
        elif triggered == "btn-today.n_clicks":
            # Aujourd'hui
            d = today.strftime("%Y-%m-%d")
            return d, d
        elif triggered == "btn-this-week.n_clicks":
            # Cette semaine (lundi à dimanche)
            lundi = today - timedelta(days=today.weekday())
            dimanche = lundi + timedelta(days=6)
            return lundi.strftime("%Y-%m-%d"), dimanche.strftime("%Y-%m-%d")
        elif triggered == "btn-this-month.n_clicks":
            # Ce mois
            premier = today.replace(day=1)
            return premier.strftime("%Y-%m-%d"), today.strftime("%Y-%m-%d")

        return dash.no_update, dash.no_update
    except Exception as e:
        logger.error("Erreur update_date_shortcuts : %s", e)
        return dash.no_update, dash.no_update


# ---------- 1b. Synchronisation des dates entre pages ----------

@dash.callback(
    Output("global-date-range", "data"),
    Input("dashboard-date-range", "start_date"),
    Input("dashboard-date-range", "end_date"),
    prevent_initial_call=True,
)
def sync_dashboard_to_global(start_date, end_date):
    """Écrit les dates du dashboard dans le store global pour synchronisation."""
    try:
        return {"start_date": start_date, "end_date": end_date, "source": "dashboard"}
    except Exception as e:
        logger.error("Erreur sync_dashboard_to_global : %s", e)
        return dash.no_update


@dash.callback(
    Output("dashboard-date-range", "start_date", allow_duplicate=True),
    Output("dashboard-date-range", "end_date", allow_duplicate=True),
    Input("global-date-range", "data"),
    prevent_initial_call=True,
)
def sync_global_to_dashboard(global_data):
    """Lit les dates du store global et met à jour le dashboard
    si la modification provient d'une autre page."""
    try:
        if not global_data or not global_data.get("start_date"):
            return dash.no_update, dash.no_update
        # Ne pas mettre à jour si la source est le dashboard lui-même
        if global_data.get("source") == "dashboard":
            return dash.no_update, dash.no_update
        return global_data["start_date"], global_data["end_date"]
    except Exception as e:
        logger.error("Erreur sync_global_to_dashboard : %s", e)
        return dash.no_update, dash.no_update


# ---------- 2. Mise à jour des cartes KPI ----------

@dash.callback(
    Output("kpi-total", "children"),
    Output("kpi-occupees", "children"),
    Output("kpi-reservees", "children"),
    Output("kpi-nettoyage", "children"),
    Output("kpi-nettoyage", "style"),
    Output("kpi-maintenance", "children"),
    Output("kpi-maintenance", "style"),
    Input("dashboard-date-range", "start_date"),
    Input("dashboard-date-range", "end_date"),
    Input("dashboard-refresh", "data"),
    Input("global-refresh", "data"),
)
def update_kpi_cards(start_date, end_date, refresh, global_refresh):
    """Met à jour les cartes KPI avec les données de la base.
    Alerte visuelle si nettoyage > 0 ou maintenance > 0 via kpi-trend."""
    try:
        kpi = dashboard_db.get_kpi_data()

        total = kpi.get("total", 0)
        occupees = kpi.get("occupees", 0)
        reservees = kpi.get("reservees", 0)
        nettoyage = kpi.get("nettoyage", 0)
        maintenance = kpi.get("maintenance", 0)
        taux = kpi.get("taux_occupation", 0)

        # Carte Total
        kpi_total = [
            html.I(className="bi bi-door-open kpi-icon", **{"aria-hidden": "true"}),
            html.Div(str(total), className="kpi-value"),
            html.Div("Total Chambres", className="kpi-label"),
            html.Span(f"Taux d'occupation : {taux}%", className="kpi-trend"),
        ]

        # Carte Occupées
        kpi_occupees = [
            html.I(className="bi bi-door-closed kpi-icon", **{"aria-hidden": "true"}),
            html.Div(str(occupees), className="kpi-value"),
            html.Div("Occupées", className="kpi-label"),
            html.Span(f"sur {total} chambres", className="kpi-trend"),
        ]

        # Carte Réservées
        kpi_reservees = [
            html.I(className="bi bi-calendar2-check kpi-icon", **{"aria-hidden": "true"}),
            html.Div(str(reservees), className="kpi-value"),
            html.Div("Réservées", className="kpi-label"),
            html.Span("en attente d'arrivée", className="kpi-trend"),
        ]

        # Carte Nettoyage (avec alerte visuelle si > 0 via trend)
        trend_nettoyage = (
            html.Span([
                bi_icon("exclamation-triangle-fill", size="12px",
                        margin_right="4px"),
                f"{nettoyage} chambre(s) en nettoyage",
            ], className="kpi-trend trend-down")
            if nettoyage > 0
            else html.Span("aucune", className="kpi-trend")
        )
        kpi_nettoyage = [
            html.I(className="bi bi-stars kpi-icon", **{"aria-hidden": "true"}),
            html.Div(str(nettoyage), className="kpi-value"),
            html.Div("Nettoyage", className="kpi-label"),
            trend_nettoyage,
        ]

        # Alerte visuelle pour nettoyage (légère variation de la couleur de fond)
        style_nettoyage = {
            "backgroundColor": "#0dcaf0",
            "boxShadow": ("0 0 20px rgba(13, 202, 240, 0.5)"
                          if nettoyage > 0 else "none"),
        }

        # Carte Maintenance (avec alerte visuelle si > 0 via trend)
        trend_maintenance = (
            html.Span([
                bi_icon("exclamation-triangle-fill", size="12px",
                        margin_right="4px"),
                f"{maintenance} chambre(s) en maintenance",
            ], className="kpi-trend trend-down")
            if maintenance > 0
            else html.Span("aucune", className="kpi-trend")
        )
        kpi_maintenance = [
            html.I(className="bi bi-tools kpi-icon", **{"aria-hidden": "true"}),
            html.Div(str(maintenance), className="kpi-value"),
            html.Div("Maintenance", className="kpi-label"),
            trend_maintenance,
        ]

        # Alerte visuelle pour maintenance
        style_maintenance = {
            "backgroundColor": "#6c757d",
            "boxShadow": ("0 0 20px rgba(108, 117, 125, 0.5)"
                          if maintenance > 0 else "none"),
        }

        return (kpi_total, kpi_occupees, kpi_reservees,
                kpi_nettoyage, style_nettoyage,
                kpi_maintenance, style_maintenance)

    except Exception as e:
        logger.error("Erreur update_kpi_cards : %s", e)
        # Retourner des valeurs par défaut en cas d'erreur
        err_style = {"backgroundColor": "#6c757d"}
        return (
            [html.Div("—", className="kpi-value")],
            [html.Div("—", className="kpi-value")],
            [html.Div("—", className="kpi-value")],
            [html.Div("—", className="kpi-value")],
            err_style,
            [html.Div("—", className="kpi-value")],
            err_style,
        )


# ---------- 3. Mise à jour de la matrice des chambres ----------

@dash.callback(
    Output("room-matrix-container", "children"),
    Output("room-counters", "children"),
    Input("dashboard-date-range", "start_date"),
    Input("dashboard-date-range", "end_date"),
    Input("dashboard-refresh", "data"),
    Input("global-refresh", "data"),
)
def update_room_matrix(start_date, end_date, refresh, global_refresh):
    """Met à jour la grille des chambres groupées par étage.
    Affiche des blocs colorés selon l'état avec animation pulse
    pour maintenance, nettoyage et départs du jour.
    Ajoute des tooltips pour les chambres occupées/réservées."""
    try:
        chambres = db.get_all_chambres()

        if not chambres:
            return (
                html.Div(className="empty-state", children=[
                    html.I(className="bi bi-door-open",
                           style={"fontSize": "3rem"},
                           **{"aria-hidden": "true"}),
                    html.Div("Aucune chambre enregistrée",
                             className="empty-title"),
                    html.Div("Ajoutez des chambres pour voir la matrice",
                             className="empty-subtitle"),
                ]),
                html.Div(),
            )

        # Récupérer les départs du jour pour le pulse de départ
        departs_today = db.get_departs_today()
        chambres_depart_ids = {
            dep.get("chambre_id") for dep in departs_today
            if dep.get("chambre_id")
        }

        # Récupérer les occupations/réservations pour les tooltips
        occupations = db.get_occupations_en_cours()
        reservations = db.get_reservations_actives()
        occ_map = {o.get("chambre_id"): o for o in occupations}
        res_map = {r.get("chambre_id"): r for r in reservations}

        # Grouper par étage (basé sur le premier chiffre du numéro)
        etages = {}
        for ch in chambres:
            numero = ch.get("numero", "0")
            etage_key = numero[0] if numero else "0"
            etage_label = f"Étage {etage_key}00"
            if etage_key not in etages:
                etages[etage_key] = {"label": etage_label, "chambres": []}
            etages[etage_key]["chambres"].append(ch)

        # Construire les compteurs d'état
        compteurs = {}
        for ch in chambres:
            etat = ch.get("etat", "libre")
            compteurs[etat] = compteurs.get(etat, 0) + 1

        counters_html = html.Div([
            html.Span(
                [
                    html.I(
                        className=f"bi bi-{ETAT_ICONS.get(etat, 'circle')}",
                        style={"fontSize": "14px", "marginRight": "4px",
                               "color": "#fff"},
                        **{"aria-hidden": "true"},
                    ),
                    f"{ETAT_LABELS.get(etat, etat)} : {count}",
                ],
                className="status-counter me-3 mb-2",
                style={
                    "backgroundColor": COLORS.get(etat, "#eee"),
                    "color": "#fff",
                    "padding": "4px 10px",
                    "borderRadius": "var(--radius-badge)",
                    "fontSize": "0.8rem",
                    "fontWeight": "500",
                },
            )
            for etat, count in compteurs.items()
        ], className="d-flex flex-wrap")

        # Construire la grille par étage
        etage_rows = []
        for etage_key in sorted(etages.keys()):
            etage_data = etages[etage_key]
            room_blocks = []

            for ch in etage_data["chambres"]:
                etat = ch.get("etat", "libre")
                color = COLORS.get(etat, "#ccc")
                ch_id = ch.get("id")

                # Classes CSS : pulse pour maintenance/nettoyage
                css_classes = "room-block"
                if etat in ("maintenance", "nettoyage"):
                    css_classes += " pulse-animation"
                # Pulse de départ pour les chambres avec départ aujourd'hui
                if ch_id in chambres_depart_ids:
                    css_classes += " pulse-animation"

                # Tooltip pour les chambres occupées/réservées
                tooltip_attrs = {}
                if etat == "occupee" and ch_id in occ_map:
                    occ = occ_map[ch_id]
                    tooltip_attrs["title"] = (
                        f"Client : {occ.get('client_nom', '—')} | "
                        f"Entrée : {format_date_fr(occ.get('date_entree', '—'))}"
                    )
                    tooltip_attrs["data-bs-toggle"] = "tooltip"
                elif etat == "reservee" and ch_id in res_map:
                    res = res_map[ch_id]
                    tooltip_attrs["title"] = (
                        f"Client : {res.get('client_nom', '—')} | "
                        f"Entrée : {format_date_fr(res.get('date_entree', '—'))} | "
                        f"Sortie : {format_date_fr(res.get('date_sortie', '—'))}"
                    )
                    tooltip_attrs["data-bs-toggle"] = "tooltip"

                room_blocks.append(
                    html.Div(
                        className=css_classes,
                        id={"type": "room-block", "index": ch["id"]},
                        style={"backgroundColor": color},
                        children=[
                            html.Strong(ch["numero"], className="room-number"),
                            html.Small(
                                ETAT_LABELS.get(etat, etat),
                                className="room-type",
                            ),
                        ],
                        n_clicks=0,
                        **tooltip_attrs,
                    )
                )

            etage_rows.append(
                html.Div([
                    html.H6([
                        bi_icon("building", size="16px",
                                margin_right="6px",
                                color="var(--color-muted)"),
                        etage_data['label'],
                    ], style={"color": "var(--color-muted)",
                              "fontWeight": "600",
                              "marginBottom": "10px"},
                       className="d-flex align-items-center"),
                    html.Div(room_blocks,
                             className="d-flex flex-wrap gap-2 mb-3"),
                ])
            )

        return etage_rows, counters_html

    except Exception as e:
        logger.error("Erreur update_room_matrix : %s", e)
        return html.P("Erreur lors du chargement des chambres.",
                      className="text-danger"), html.Div()


# ---------- 4. Modal chambre (affichage au clic) ----------

@dash.callback(
    Output("room-modal", "is_open"),
    Output("room-modal-title", "children"),
    Output("room-modal-body", "children"),
    Output("room-modal-actions", "children"),
    Input({"type": "room-block", "index": ALL}, "n_clicks"),
    State({"type": "room-block", "index": ALL}, "id"),
    prevent_initial_call=True,
)
def update_room_modal(n_clicks, room_ids):
    """Affiche la modal avec les détails et actions contextuelles
    lorsqu'on clique sur un bloc chambre."""
    try:
        # Identifier quelle chambre a été cliquée
        if not n_clicks or all(n == 0 for n in n_clicks):
            return dash.no_update, dash.no_update, dash.no_update, dash.no_update

        # Trouver l'index du clic
        clicked_idx = None
        for i, n in enumerate(n_clicks):
            if n > 0:
                clicked_idx = i

        if clicked_idx is None or clicked_idx >= len(room_ids):
            return dash.no_update, dash.no_update, dash.no_update, dash.no_update

        chambre_id = room_ids[clicked_idx]["index"]

        # Récupérer les détails de la chambre
        chambre = db.get_chambre_by_id(chambre_id)
        if not chambre:
            return True, "Erreur", html.P("Chambre introuvable."), html.Div()

        etat = chambre.get("etat", "libre")
        numero = chambre.get("numero", "?")
        ctype = chambre.get("type", "Standard")
        prix = chambre.get("prix", 0)
        color = COLORS.get(etat, "#ccc")
        etat_icon = ETAT_ICONS.get(etat, "circle")

        # Titre de la modal
        title = f"Chambre {numero} — {ETAT_LABELS.get(etat, etat)}"

        # Corps de la modal avec informations détaillées
        body_elements = [
            # En-tête avec état coloré et icône Bootstrap
            html.Div([
                html.I(className=f"bi bi-{etat_icon}",
                       style={"fontSize": "24px", "marginRight": "8px",
                              "color": color},
                       **{"aria-hidden": "true"}),
                html.Span(ETAT_LABELS.get(etat, etat),
                          style={"fontSize": "18px", "fontWeight": "600",
                                 "color": color}),
            ], className="mb-3"),
            dbc.Row([
                dbc.Col([
                    html.Strong("Numéro : "),
                    html.Span(numero),
                ], width=6),
                dbc.Col([
                    html.Strong("Type : "),
                    html.Span(ctype),
                ], width=6),
            ], className="mb-2"),
            dbc.Row([
                dbc.Col([
                    html.Strong("Prix / nuit : "),
                    format_ar_mono(prix),
                ], width=6),
                dbc.Col([
                    html.Strong("État : "),
                    html.Span(ETAT_LABELS.get(etat, etat),
                              style={"color": color, "fontWeight": "600"}),
                ], width=6),
            ], className="mb-2"),
        ]

        # Ajouter le commentaire d'état si disponible
        if chambre.get("etat_commentaire"):
            body_elements.append(
                html.Div([
                    html.Strong("Commentaire : "),
                    html.Span(chambre["etat_commentaire"],
                              style={"fontStyle": "italic"}),
                ], className="mb-2")
            )

        # Ajouter la date de début d'activité pour maintenance/nettoyage
        if etat in ("maintenance", "nettoyage") and chambre.get("etat_date"):
            body_elements.append(
                html.Div([
                    html.Strong("Début d'activité : "),
                    html.Span(format_date_fr(chambre["etat_date"]),
                              className="mono"),
                ], className="mb-2")
            )

        # Ajouter les infos d'occupation en cours
        if etat == "occupee":
            occupations = db.get_occupations_en_cours()
            occ_chambre = [o for o in occupations
                           if o.get("chambre_id") == chambre_id]
            if occ_chambre:
                occ = occ_chambre[0]
                body_elements.append(html.Hr())
                body_elements.append(
                    html.Div([
                        html.H6([
                            bi_icon("person-fill", size="18px",
                                    margin_right="6px",
                                    color="var(--color-danger)"),
                            "Client en cours",
                        ], style={"color": "var(--color-danger)"},
                           className="d-flex align-items-center"),
                        html.P([
                            html.Strong("Nom : "),
                            html.Span(occ.get("client_nom", "—")),
                            html.Br(),
                            html.Strong("CIN : "),
                            html.Span(occ.get("client_cin", "—"),
                                      className="mono"),
                            html.Br(),
                            html.Strong("Entrée : "),
                            html.Span(format_date_fr(occ.get("date_entree", "—"))),
                            html.Br(),
                            html.Strong("Montant : "),
                            format_ar_mono(occ.get("montant", 0)),
                        ]),
                    ])
                )

        # Ajouter les infos de réservation si réservée
        if etat == "reservee":
            reservations = db.get_reservations_actives()
            res_chambre = [r for r in reservations
                           if r.get("chambre_id") == chambre_id]
            if res_chambre:
                res = res_chambre[0]
                paiement_confirme = res.get("paiement_confirme", False)
                paiement_icon = (
                    bi_icon("check-circle-fill", size="14px",
                            margin_right="4px", color="var(--color-success)")
                    if paiement_confirme
                    else bi_icon("x-circle-fill", size="14px",
                                 margin_right="4px",
                                 color="var(--color-danger)")
                )
                paiement_text = (
                    "Confirmé" if paiement_confirme else "Non confirmé"
                )
                body_elements.append(html.Hr())
                body_elements.append(
                    html.Div([
                        html.H6([
                            bi_icon("calendar2-check", size="18px",
                                    margin_right="6px",
                                    color="var(--color-warning)"),
                            "Réservation active",
                        ], style={"color": "var(--color-warning)"},
                           className="d-flex align-items-center"),
                        html.P([
                            html.Strong("Client : "),
                            html.Span(res.get("client_nom", "—")),
                            html.Br(),
                            html.Strong("Entrée : "),
                            html.Span(format_date_fr(res.get("date_entree", "—"))),
                            html.Br(),
                            html.Strong("Sortie : "),
                            html.Span(format_date_fr(res.get("date_sortie", "—"))),
                            html.Br(),
                            html.Strong("Paiement : "),
                            html.Span([paiement_icon, paiement_text]),
                            html.Br(),
                            html.Strong("Montant : "),
                            format_ar_mono(res.get("montant", 0)),
                        ]),
                    ])
                )

        # Actions contextuelles selon l'état
        actions = []
        if etat == "libre":
            actions = [
                dbc.Button([
                    bi_icon("calendar-plus", size="16px",
                            margin_right="6px"),
                    "Nouvelle réservation",
                ], color="warning", size="sm",
                    href=f"/actions?tab=tab-reservation&chambre={chambre_id}",
                    className="me-2 mb-2"),
                dbc.Button([
                    bi_icon("box-arrow-in-right", size="16px",
                            margin_right="6px"),
                    "Check-in direct",
                ], color="success", size="sm",
                    href=f"/actions?tab=tab-checkin&chambre={chambre_id}",
                    className="me-2 mb-2"),
                dbc.Button([
                    bi_icon("tools", size="16px",
                            margin_right="6px"),
                    "Mettre en maintenance",
                ], color="secondary", size="sm",
                    id={"type": "btn-maintenance", "index": chambre_id},
                    className="me-2 mb-2"),
                dbc.Button([
                    bi_icon("stars", size="16px",
                            margin_right="6px"),
                    "Mettre en nettoyage",
                ], color="info", size="sm",
                    id={"type": "btn-nettoyage", "index": chambre_id},
                    className="mb-2"),
            ]
        elif etat == "occupee":
            actions = [
                dbc.Button([
                    bi_icon("box-arrow-left", size="16px",
                            margin_right="6px"),
                    "Check-out",
                ], color="danger", size="sm",
                    id={"type": "btn-checkout", "index": chambre_id},
                    className="me-2 mb-2"),
                dbc.Button([
                    bi_icon("stars", size="16px",
                            margin_right="6px"),
                    "Nettoyage après départ",
                ], color="info", size="sm",
                    id={"type": "btn-nettoyage-after", "index": chambre_id},
                    className="mb-2"),
            ]
        elif etat == "reservee":
            actions = [
                dbc.Button([
                    bi_icon("box-arrow-in-right", size="16px",
                            margin_right="6px"),
                    "Check-in (réservation)",
                ], color="success", size="sm",
                    id={"type": "btn-checkin-res", "index": chambre_id},
                    className="me-2 mb-2"),
                dbc.Button([
                    bi_icon("x-circle", size="16px",
                            margin_right="6px"),
                    "Annuler réservation",
                ], color="danger", size="sm",
                    id={"type": "btn-cancel-res", "index": chambre_id},
                    className="mb-2"),
            ]
        elif etat == "nettoyage":
            actions = [
                dbc.Button([
                    bi_icon("check-circle", size="16px",
                            margin_right="6px"),
                    "Nettoyage terminé → Libre",
                ], color="success", size="sm",
                    id={"type": "btn-liberer", "index": chambre_id},
                    className="me-2 mb-2"),
            ]
        elif etat == "maintenance":
            actions = [
                dbc.Button([
                    bi_icon("check-circle", size="16px",
                            margin_right="6px"),
                    "Maintenance terminée → Libre",
                ], color="success", size="sm",
                    id={"type": "btn-liberer", "index": chambre_id},
                    className="me-2 mb-2"),
            ]

        return True, title, html.Div(body_elements), html.Div(actions)

    except Exception as e:
        logger.error("Erreur update_room_modal : %s", e)
        return True, "Erreur", html.P(f"Erreur : {e}"), html.Div()


# ---------- 5. Fermer la modal chambre ----------

@dash.callback(
    Output("room-modal", "is_open", allow_duplicate=True),
    Input("close-room-modal-btn", "n_clicks"),
    prevent_initial_call=True,
)
def close_room_modal(n_clicks):
    """Ferme la modal des détails chambre."""
    try:
        if n_clicks:
            return False
        return dash.no_update
    except Exception as e:
        logger.error("Erreur close_room_modal : %s", e)
        return dash.no_update


# ---------- 6. Barre empilée : répartition par état ----------

@dash.callback(
    Output("stacked-bar-chart", "figure"),
    Input("dashboard-date-range", "start_date"),
    Input("dashboard-date-range", "end_date"),
    Input("dashboard-refresh", "data"),
    Input("global-refresh", "data"),
    State("dark-mode-store", "data"),
)
def update_stacked_bar(start_date, end_date, refresh, global_refresh, dark_mode):
    """Met à jour le graphique en barre empilée montrant la répartition
    du temps par état (occupation, réservation, libre, nettoyage, maintenance)."""
    try:
        sd, ed = parse_date_range(start_date, end_date)
        data = dashboard_db.get_stacked_bar_data(sd, ed)
        dark = get_dark_layout(dark_mode)

        categories = ["Occupation", "Réservation", "Libre",
                       "Nettoyage", "Maintenance"]
        values = [
            data.get("occupation", 0),
            data.get("reservation", 0),
            data.get("libre", 0),
            data.get("nettoyage", 0),
            data.get("maintenance", 0),
        ]
        colors_bar = ["#dc3545", "#fd7e14", "#198754", "#0dcaf0", "#6c757d"]

        # Vérifier s'il y a des données
        total_val = sum(values)
        if total_val == 0:
            return make_empty_figure(
                "Aucune donnée disponible",
                "Les données de répartition apparaîtront ici",
                dark_mode,
            )

        fig = go.Figure()
        for cat, val, col in zip(categories, values, colors_bar):
            fig.add_trace(go.Bar(
                name=cat,
                x=["Période"],
                y=[val],
                marker_color=col,
                text=[f"{val} j"],
                textposition="inside",
                hovertemplate=f"{cat}: {val} jours<extra></extra>",
            ))

        fig.update_layout(
            barmode="stack",
            paper_bgcolor=dark["paper_bgcolor"],
            plot_bgcolor=dark["plot_bgcolor"],
            font_color=dark["font_color"],
            title=dict(
                text="Chambres-jours par état",
                font=dict(size=14, color=dark["title_color"]),
            ),
            legend=dict(
                orientation="h",
                yanchor="bottom", y=1.02,
                xanchor="center", x=0.5,
                font=dict(size=11, color=dark["font_color"]),
            ),
            margin=dict(l=40, r=20, t=60, b=40),
            xaxis=dict(showgrid=False),
            yaxis=dict(
                title="Jours",
                gridcolor=dark["grid_color"],
                gridwidth=1,
            ),
        )

        return fig

    except Exception as e:
        logger.error("Erreur update_stacked_bar : %s", e)
        return go.Figure()


# ---------- 7. Courbe revenus + tendance occupation ----------

@dash.callback(
    Output("revenue-chart", "figure"),
    Input("dashboard-date-range", "start_date"),
    Input("dashboard-date-range", "end_date"),
    Input("dashboard-refresh", "data"),
    Input("global-refresh", "data"),
    State("dark-mode-store", "data"),
)
def update_revenue_chart(start_date, end_date, refresh, global_refresh, dark_mode):
    """Met à jour le graphique en courbe combinant les revenus quotidiens
    et le taux d'occupation sur la période sélectionnée."""
    try:
        sd, ed = parse_date_range(start_date, end_date)
        revenus = dashboard_db.get_revenus_par_jour(sd, ed)
        tendance = dashboard_db.get_occupation_tendance(sd, ed)
        dark = get_dark_layout(dark_mode)

        dates_rev = [r["date"] for r in revenus]
        montants = [r["revenus"] for r in revenus]

        dates_occ = [t["date"] for t in tendance]
        taux = [t["taux"] for t in tendance]

        # Vérifier s'il y a des données
        if not dates_rev and not dates_occ:
            return make_empty_figure(
                "Aucune donnée disponible",
                "Les revenus et tendances apparaîtront ici",
                dark_mode,
            )

        fig = go.Figure()

        # Axe Y gauche : Revenus
        fig.add_trace(go.Scatter(
            x=dates_rev,
            y=montants,
            name="Revenus (Ar)",
            line=dict(color="#198754", width=2.5),
            fill="tozeroy",
            fillcolor="rgba(25, 135, 84, 0.1)",
            hovertemplate="Revenus : %{y:,.0f} Ar<extra></extra>".replace(
                ",", " "),
            yaxis="y",
        ))

        # Axe Y droit : Taux d'occupation
        fig.add_trace(go.Scatter(
            x=dates_occ,
            y=taux,
            name="Taux occupation (%)",
            line=dict(color="#dc3545", width=2, dash="dot"),
            hovertemplate="Occupation : %{y:.1f}%<extra></extra>",
            yaxis="y2",
        ))

        fig.update_layout(
            paper_bgcolor=dark["paper_bgcolor"],
            plot_bgcolor=dark["plot_bgcolor"],
            font_color=dark["font_color"],
            title=dict(
                text="Revenus & Occupation",
                font=dict(size=14, color=dark["title_color"]),
            ),
            legend=dict(
                orientation="h",
                yanchor="bottom", y=1.02,
                xanchor="center", x=0.5,
                font=dict(size=11, color=dark["font_color"]),
            ),
            margin=dict(l=60, r=60, t=60, b=40),
            xaxis=dict(
                showgrid=False,
                tickformat="%d/%m",
                tickangle=-45,
            ),
            yaxis=dict(
                title=dict(text="Revenus (Ar)", font=dict(color="#198754")),
                tickfont=dict(color="#198754"),
                gridcolor=dark["grid_color"],
            ),
            yaxis2=dict(
                title=dict(text="Taux occupation (%)", font=dict(color="#dc3545")),
                tickfont=dict(color="#dc3545"),
                overlaying="y",
                side="right",
                range=[0, 100],
                showgrid=False,
            ),
        )

        return fig

    except Exception as e:
        logger.error("Erreur update_revenue_chart : %s", e)
        return go.Figure()


# ---------- 8. Revenus par chambre ----------

@dash.callback(
    Output("revenue-by-room-chart", "figure"),
    Input("dashboard-date-range", "start_date"),
    Input("dashboard-date-range", "end_date"),
    Input("dashboard-refresh", "data"),
    Input("global-refresh", "data"),
    State("dark-mode-store", "data"),
)
def update_revenue_by_room(start_date, end_date, refresh, global_refresh, dark_mode):
    """Met à jour le graphique en barre des revenus par chambre."""
    try:
        sd, ed = parse_date_range(start_date, end_date)
        data = dashboard_db.get_revenus_par_chambre(sd, ed)
        dark = get_dark_layout(dark_mode)

        if not data:
            return make_empty_figure(
                "Aucune donnée de revenu",
                "Les revenus par chambre apparaîtront ici",
                dark_mode,
            )

        numeros = [f"Ch. {d['numero']}" for d in data]
        revenus = [d.get("total_revenus", 0) or 0 for d in data]

        # Dégradé de couleurs du plus faible au plus fort
        max_rev = max(revenus) if revenus else 1
        colors = [
            f"rgba(220, 53, 69, {max(0.3, v / max_rev)})"
            for v in revenus
        ]

        fig = go.Figure(go.Bar(
            x=numeros,
            y=revenus,
            marker_color=colors,
            text=[format_ar(v) for v in revenus],
            textposition="outside",
            textfont=dict(size=10, color=dark["font_color"]),
            hovertemplate=(
                "Chambre %{x}<br>"
                "Revenus : %{y:,.0f} Ar<extra></extra>"
            ).replace(",", " "),
        ))

        fig.update_layout(
            paper_bgcolor=dark["paper_bgcolor"],
            plot_bgcolor=dark["plot_bgcolor"],
            font_color=dark["font_color"],
            title=dict(
                text="Revenus par chambre",
                font=dict(size=14, color=dark["title_color"]),
            ),
            margin=dict(l=60, r=20, t=50, b=60),
            xaxis=dict(
                title="Chambre",
                showgrid=False,
                tickangle=-45,
            ),
            yaxis=dict(
                title="Revenus (Ar)",
                gridcolor=dark["grid_color"],
            ),
        )

        return fig

    except Exception as e:
        logger.error("Erreur update_revenue_by_room : %s", e)
        return go.Figure()


# ---------- 9. Clients par chambre ----------

@dash.callback(
    Output("clients-by-room-chart", "figure"),
    Input("dashboard-date-range", "start_date"),
    Input("dashboard-date-range", "end_date"),
    Input("dashboard-refresh", "data"),
    Input("global-refresh", "data"),
    State("dark-mode-store", "data"),
)
def update_clients_by_room(start_date, end_date, refresh, global_refresh, dark_mode):
    """Met à jour le graphique en barre du nombre de clients par chambre."""
    try:
        sd, ed = parse_date_range(start_date, end_date)
        data = dashboard_db.get_clients_par_chambre(sd, ed)
        dark = get_dark_layout(dark_mode)

        if not data:
            return make_empty_figure(
                "Aucune donnée client",
                "Les données clients par chambre apparaîtront ici",
                dark_mode,
            )

        numeros = [f"Ch. {d['numero']}" for d in data]
        nb_clients = [d.get("nb_clients", 0) for d in data]

        # Couleur dégradée
        max_c = max(nb_clients) if nb_clients else 1
        colors = [
            f"rgba(13, 110, 253, {max(0.3, c / max_c)})"
            for c in nb_clients
        ]

        fig = go.Figure(go.Bar(
            x=numeros,
            y=nb_clients,
            marker_color=colors,
            text=[str(c) for c in nb_clients],
            textposition="outside",
            textfont=dict(size=12, color=dark["font_color"]),
            hovertemplate="Chambre %{x}<br>Clients : %{y}<extra></extra>",
        ))

        fig.update_layout(
            paper_bgcolor=dark["paper_bgcolor"],
            plot_bgcolor=dark["plot_bgcolor"],
            font_color=dark["font_color"],
            title=dict(
                text="Clients par chambre",
                font=dict(size=14, color=dark["title_color"]),
            ),
            margin=dict(l=60, r=20, t=50, b=60),
            xaxis=dict(
                title="Chambre",
                showgrid=False,
                tickangle=-45,
            ),
            yaxis=dict(
                title="Nombre de clients",
                gridcolor=dark["grid_color"],
                dtick=1,
            ),
        )

        return fig

    except Exception as e:
        logger.error("Erreur update_clients_by_room : %s", e)
        return go.Figure()


# ---------- 10. Tâches du jour (arrivées / départs) ----------

@dash.callback(
    Output("tasks-today-container", "children"),
    Output("tasks-count-badge", "children"),
    Input("dashboard-date-range", "start_date"),
    Input("dashboard-date-range", "end_date"),
    Input("tasks-interval", "n_intervals"),
    Input("dashboard-refresh", "data"),
    Input("global-refresh", "data"),
)
def update_tasks_today(start_date, end_date, n_intervals, refresh, global_refresh):
    """Met à jour le widget des tâches du jour avec les arrivées
    et départs, incluant un bouton de check-in rapide."""
    try:
        arrivees = db.get_arrivees_today()
        departs = db.get_departs_today()

        total_tasks = len(arrivees) + len(departs)

        # Section Arrivées
        arrivees_section = []
        if arrivees:
            for res in arrivees:
                chambre_numero = res.get("numero", "—")
                client_nom = res.get("client_nom", "—")
                date_sortie = res.get("date_sortie", "—")
                paiement = res.get("paiement_confirme", 0)
                montant = res.get("montant", 0)
                res_id = res.get("id")

                paiement_icon = (
                    bi_icon("check-circle-fill", size="12px",
                            margin_right="4px", color="var(--color-success)")
                    if paiement
                    else bi_icon("x-circle-fill", size="12px",
                                 margin_right="4px",
                                 color="var(--color-danger)")
                )
                paiement_text = "Payé" if paiement else "Non payé"

                arrivees_section.append(
                    dbc.Card([
                        dbc.CardBody([
                            dbc.Row([
                                dbc.Col([
                                    html.Div([
                                        bi_icon("box-arrow-in-right",
                                                size="18px",
                                                margin_right="6px",
                                                color="var(--color-success)"),
                                        html.Strong(client_nom),
                                    ]),
                                    html.Small([
                                        f"Ch. {chambre_numero} | "
                                        f"Sortie : {format_date_fr(date_sortie)} | ",
                                        format_ar_mono(montant),
                                        f" | ",
                                        html.Span([paiement_icon,
                                                   paiement_text]),
                                    ], style={"color": "var(--color-muted)"}),
                                ], width=9),
                                dbc.Col([
                                    dbc.Button([
                                        bi_icon("check-lg", size="14px",
                                                margin_right="4px"),
                                        "Check-in",
                                    ], size="sm", color="success",
                                        id={"type": "quick-checkin-btn",
                                            "index": res_id},
                                        className="float-end"),
                                ], width=3),
                            ], align="center"),
                        ]),
                    ], className="mb-2",
                        style={"borderLeft":
                               "4px solid var(--color-success)",
                               "borderRadius": "8px"})
                )
        else:
            arrivees_section.append(
                html.Div(className="d-flex align-items-center", children=[
                    bi_icon("check-circle", size="16px",
                            margin_right="6px",
                            color="var(--color-success)"),
                    html.Span("Aucune arrivée prévue aujourd'hui",
                              className="text-muted"),
                ])
            )

        # Section Départs
        departs_section = []
        if departs:
            for dep in departs:
                chambre_numero = dep.get("numero", "—")
                client_nom = dep.get("client_nom", "—")
                source = dep.get("source", "—")

                departs_section.append(
                    dbc.Card([
                        dbc.CardBody([
                            dbc.Row([
                                dbc.Col([
                                    html.Div([
                                        bi_icon("box-arrow-left",
                                                size="18px",
                                                margin_right="6px",
                                                color="var(--color-danger)"),
                                        html.Strong(client_nom),
                                    ]),
                                    html.Small(
                                        f"Ch. {chambre_numero} | "
                                        f"Source : {source}",
                                        style={"color": "var(--color-muted)"},
                                    ),
                                ], width=9),
                                dbc.Col([
                                    dbc.Button([
                                        bi_icon("door-open", size="14px",
                                                margin_right="4px"),
                                        "Check-out",
                                    ], size="sm", color="danger",
                                        id={"type": "quick-checkout-btn",
                                            "index": dep.get("chambre_id")},
                                        className="float-end"),
                                ], width=3),
                            ], align="center"),
                        ]),
                    ], className="mb-2",
                        style={"borderLeft":
                               "4px solid var(--color-danger)",
                               "borderRadius": "8px"})
                )
        else:
            departs_section.append(
                html.Div(className="d-flex align-items-center", children=[
                    bi_icon("check-circle", size="16px",
                            margin_right="6px",
                            color="var(--color-success)"),
                    html.Span("Aucun départ prévu aujourd'hui",
                              className="text-muted"),
                ])
            )

        layout = html.Div([
            # Arrivées
            html.H6([
                bi_icon("box-arrow-in-right", size="18px",
                        margin_right="6px", color="var(--color-success)"),
                f"Arrivées ({len(arrivees)})",
            ], style={"color": "var(--color-success)"},
               className="d-flex align-items-center"),
            html.Div(arrivees_section, className="mb-3"),

            html.Hr(),

            # Départs
            html.H6([
                bi_icon("box-arrow-left", size="18px",
                        margin_right="6px", color="var(--color-danger)"),
                f"Départs ({len(departs)})",
            ], style={"color": "var(--color-danger)"},
               className="d-flex align-items-center"),
            html.Div(departs_section),
        ])

        return layout, str(total_tasks)

    except Exception as e:
        logger.error("Erreur update_tasks_today : %s", e)
        return html.P("Erreur lors du chargement des tâches.",
                      className="text-danger"), "0"


# ---------- 11. Check-in rapide depuis les tâches du jour ----------

@dash.callback(
    Output("dashboard-refresh", "data", allow_duplicate=True),
    Output("global-refresh", "data", allow_duplicate=True),
    Output("dashboard-toast", "is_open", allow_duplicate=True),
    Output("dashboard-toast", "children", allow_duplicate=True),
    Output("dashboard-toast", "icon", allow_duplicate=True),
    Input({"type": "quick-checkin-btn", "index": ALL}, "n_clicks"),
    Input({"type": "quick-checkout-btn", "index": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def quick_checkin_callback(checkin_clicks, checkout_clicks):
    """Gère les actions rapides de check-in et check-out
    depuis le widget des tâches du jour.
    Met à jour le déclencheur de rafraîchissement et affiche un toast."""
    try:
        triggered = callback_context.triggered
        if not triggered or not triggered[0]["value"]:
            return (dash.no_update, dash.no_update, dash.no_update,
                    dash.no_update, dash.no_update)

        prop_id = triggered[0]["prop_id"]


        # Check-in rapide
        if "quick-checkin-btn" in prop_id:
            # Extraire l'ID de réservation depuis le prop_id
            import json
            try:
                # Format : {"type":"quick-checkin-btn","index":N}.n_clicks
                id_part = prop_id.replace(".n_clicks", "")
                id_dict = json.loads(id_part)
                reservation_id = id_dict.get("index")
            except (json.JSONDecodeError, KeyError):
                logger.error(
                    "Impossible de parser l'ID de réservation : %s", prop_id)
                return (dash.no_update, dash.no_update, True,
                        "Erreur : identifiant de réservation invalide.",
                        "danger")

            success, message = db.checkin_from_reservation(reservation_id)
            if success:
                # Mettre à jour le déclencheur de rafraîchissement
                new_refresh = datetime.now().isoformat()
                return new_refresh, new_refresh, True, message, "primary"
            else:
                return dash.no_update, dash.no_update, True, message, "danger"

        # Check-out rapide
        elif "quick-checkout-btn" in prop_id:
            import json
            try:
                id_part = prop_id.replace(".n_clicks", "")
                id_dict = json.loads(id_part)
                chambre_id = id_dict.get("index")
            except (json.JSONDecodeError, KeyError):
                logger.error(
                    "Impossible de parser l'ID de chambre : %s", prop_id)
                return (dash.no_update, dash.no_update, True,
                        "Erreur : identifiant de chambre invalide.",
                        "danger")

            success, message = db.liberer_chambre(chambre_id)
            if success:
                new_refresh = datetime.now().isoformat()
                return new_refresh, new_refresh, True, message, "primary"
            else:
                return dash.no_update, dash.no_update, True, message, "danger"

        return (dash.no_update, dash.no_update, dash.no_update,
                dash.no_update, dash.no_update)

    except Exception as e:
        logger.error("Erreur quick_checkin_callback : %s", e)
        return dash.no_update, dash.no_update, True, f"Erreur : {e}", "danger"


# ---------- 12. Actions depuis la modal chambre ----------

@dash.callback(
    Output("dashboard-refresh", "data", allow_duplicate=True),
    Output("global-refresh", "data", allow_duplicate=True),
    Output("dashboard-toast", "is_open", allow_duplicate=True),
    Output("dashboard-toast", "children", allow_duplicate=True),
    Output("dashboard-toast", "icon", allow_duplicate=True),
    Output("room-modal", "is_open", allow_duplicate=True),
    Input({"type": "btn-checkout", "index": ALL}, "n_clicks"),
    Input({"type": "btn-liberer", "index": ALL}, "n_clicks"),
    Input({"type": "btn-maintenance", "index": ALL}, "n_clicks"),
    Input({"type": "btn-nettoyage", "index": ALL}, "n_clicks"),
    Input({"type": "btn-checkin-res", "index": ALL}, "n_clicks"),
    Input({"type": "btn-cancel-res", "index": ALL}, "n_clicks"),
    Input({"type": "btn-nettoyage-after", "index": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def handle_modal_actions(checkout, liberer, maintenance, nettoyage,
                         checkin_res, cancel_res, nettoyage_after):
    """Gère les actions contextuelles depuis la modal chambre :
    check-out, libération, mise en maintenance/nettoyage, check-in réservation,
    annulation réservation, nettoyage après départ."""
    try:
        triggered = callback_context.triggered
        if not triggered or not triggered[0]["value"]:
            return (dash.no_update, dash.no_update, dash.no_update,
                    dash.no_update, dash.no_update, dash.no_update)

        prop_id = triggered[0]["prop_id"]


        import json

        # Extraire le type d'action et l'ID de chambre
        try:
            id_part = prop_id.replace(".n_clicks", "")
            id_dict = json.loads(id_part)
            action_type = id_dict.get("type", "")
            chambre_id = id_dict.get("index")
        except (json.JSONDecodeError, KeyError):
            logger.error("Impossible de parser l'action : %s", prop_id)
            return (dash.no_update, dash.no_update, True,
                    "Erreur : action invalide.", "danger", False)

        success = False
        message = ""

        if action_type == "btn-checkout":
            success, message = db.liberer_chambre(chambre_id)

        elif action_type == "btn-liberer":
            success, message = db.remettre_libre(chambre_id)

        elif action_type == "btn-maintenance":
            success, message = db.mettre_en_maintenance(chambre_id)

        elif action_type == "btn-nettoyage":
            success, message = db.mettre_en_nettoyage(chambre_id)

        elif action_type == "btn-nettoyage-after":
            # D'abord libérer, puis mettre en nettoyage
            ok1, msg1 = db.liberer_chambre(chambre_id)
            if ok1:
                success, message = db.mettre_en_nettoyage(chambre_id)
            else:
                success, message = ok1, msg1

        elif action_type == "btn-checkin-res":
            # Trouver la réservation active pour cette chambre
            reservations = db.get_reservations_actives()
            res_chambre = [r for r in reservations
                           if r.get("chambre_id") == chambre_id]
            if res_chambre:
                success, message = db.checkin_from_reservation(
                    res_chambre[0]["id"])
            else:
                success, message = False, "Aucune réservation active trouvée."

        elif action_type == "btn-cancel-res":
            reservations = db.get_reservations_actives()
            res_chambre = [r for r in reservations
                           if r.get("chambre_id") == chambre_id]
            if res_chambre:
                success, message = db.annuler_reservation(
                    res_chambre[0]["id"])
            else:
                success, message = False, "Aucune réservation active trouvée."

        if success:
            new_refresh = datetime.now().isoformat()
            return new_refresh, new_refresh, True, message, "primary", False
        else:
            return (dash.no_update, dash.no_update, True, message, "danger",
                    dash.no_update if not success else False)

    except Exception as e:
        logger.error("Erreur handle_modal_actions : %s", e)
        return (dash.no_update, dash.no_update, True, f"Erreur : {e}", "danger",
                dash.no_update)
