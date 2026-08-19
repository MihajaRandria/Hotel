"""
pages/operations.py - Page Tableau de l'application hôtelière
Diagramme de Gantt, Tableau - Réservations, Occupations, Nettoyage & Maintenance avec filtres, pagination et export Excel/CSV.
Correction Défaut 11 : export Excel côté client via dcc.Download.
Ajout : export CSV avec visibilité entrée/sortie nettoyage et maintenance.
Ajout : raccourcis de période (M-1 Glissante par défaut), badge compteur d'enregistrements.
"""

from __future__ import annotations

import dash
from dash import html, dcc, Input, Output, State, callback_context
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
import plotly.express as px
import sys
import os
import csv
from datetime import datetime, timedelta

# Ajout du répertoire parent pour les imports des modules db et dashboard_db
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import db
import dashboard_db
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
import io
import logging

logger = logging.getLogger(__name__)

# Enregistrement de la page dans le routeur Dash
dash.register_page(__name__, path="/operations", name="Tableau")

# ===================== CONSTANTES =====================

# Couleurs pour le diagramme de Gantt par désignation
GANTT_COLORS = {
    "Occupation": "#e74c3c",
    "Réservation": "#f39c12",
    "Libre": "#27ae60",
    "Maintenance": "#95a5a6",
    "Nettoyage": "#3498db",
}

# Nombre de lignes par page pour le tableau d'audit
ROWS_PER_PAGE = 15


# ===================== FONCTIONS UTILITAIRES =====================

def formater_montant(valeur):
    """Formate un montant en Ariary avec séparateur de milliers (espace)."""
    try:
        return f"{float(valeur):,.0f} Ar".replace(",", " ")
    except (ValueError, TypeError):
        return "0 Ar"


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


def get_m1_range():
    """Retourne la plage de dates M-1 (mois précédent complet)."""
    today = datetime.today()
    first_day_current = today.replace(day=1)
    last_day_prev = first_day_current - timedelta(days=1)
    first_day_prev = last_day_prev.replace(day=1)
    return first_day_prev.strftime("%Y-%m-%d"), last_day_prev.strftime("%Y-%m-%d")


def get_m1_glissante_range():
    """Retourne la plage de dates M-1 glissante (aujourd'hui - 30 jours à aujourd'hui)."""
    today = datetime.today()
    start = today - timedelta(days=30)
    return start.strftime("%Y-%m-%d"), today.strftime("%Y-%m-%d")


def get_statut_label(statut):
    """Retourne le libellé lisible d'un statut."""
    labels = {
        "active": "Active",
        "terminee": "Terminée",
        "annulee": "Annulée",
        "en_cours": "En cours",
        "libre": "Libre",
    }
    return labels.get(statut, statut)


def get_source_label(source):
    """Retourne le libellé lisible d'une source."""
    labels = {
        "reservation": "Réservation",
        "occupation": "Occupation",
        "nettoyage": "Nettoyage",
        "maintenance": "Maintenance",
        "liberation_maintenance": "Fin maintenance/nettoyage",
    }
    return labels.get(source, source)


# ===================== LAYOUT =====================

def layout(**kwargs):
    """Retourne le layout complet de la page Tableau - Réservations, Occupations, Nettoyage & Maintenance.
    **kwargs est requis car Dash appelle layout() avec les paramètres URL."""

    # Dates par défaut : M-1 glissante (aujourd'hui - 30 jours à aujourd'hui)
    date_debut_defaut, date_fin_defaut = get_m1_glissante_range()

    return html.Div([
        # En-tête de la page
        html.Div(className="d-flex align-items-center mb-4", children=[
            html.I(
                className="bi bi-table me-2",
                style={"fontSize": "32px", "color": "var(--bs-primary)"},
                **{"aria-hidden": "true"},
            ),
            html.H3("Tableau - Réservations, Occupations, Nettoyage & Maintenance", className="mb-0"),
        ]),

        # Sélecteur de dates avec raccourcis
        dbc.Card(className="mb-4", children=[
            dbc.CardBody(children=[
                html.Div(className="d-flex align-items-center flex-wrap gap-3", children=[
                    html.I(
                        className="bi bi-calendar-range",
                        style={"fontSize": "24px", "color": "var(--bs-secondary)"},
                        **{"aria-hidden": "true"},
                    ),
                    html.Label("Période :", className="fw-bold mb-0"),
                    dcc.DatePickerRange(
                        id="ops-date-range",
                        start_date=date_debut_defaut,
                        end_date=date_fin_defaut,
                        display_format="DD/MM/YYYY",
                        className="dcc-datepicker",
                    ),
                    html.Div(className="d-flex gap-1 ms-2", children=[
                        dbc.Button("M-1", size="sm",
                                   color="primary", className="mb-1",
                                   id="ops-btn-m1"),
                        dbc.Button("M-1 Glissante", size="sm",
                                   color="primary", className="mb-1",
                                   id="ops-btn-m1-glissante"),
                        dbc.Button("Aujourd'hui", size="sm",
                                   color="outline-primary", className="mb-1",
                                   id="ops-btn-today"),
                        dbc.Button("Ce mois", size="sm",
                                   color="outline-primary", className="mb-1",
                                   id="ops-btn-this-month"),
                    ]),
                ]),
            ]),
        ]),

        # Section Diagramme de Gantt
        dbc.Card(className="mb-4", children=[
            dbc.CardHeader(className="d-flex align-items-center", children=[
                html.I(
                    className="bi bi-bar-chart-steps me-2",
                    style={"fontSize": "22px", "color": "var(--bs-primary)"},
                    **{"aria-hidden": "true"},
                ),
                html.Span("Diagramme de Gantt - Occupation des chambres", className="fw-bold"),
            ]),
            dbc.CardBody(children=[
                dcc.Loading(
                    type="circle",
                    children=dcc.Graph(id="gantt-chart", config={"displayModeBar": True}),
                ),
                # État vide du diagramme de Gantt
                html.Div(
                    id="gantt-empty-state",
                    className="empty-state d-flex flex-column align-items-center justify-content-center py-5",
                    style={"display": "none"},
                    children=[
                        html.I(
                            className="bi bi-bar-chart-steps",
                            style={"fontSize": "48px", "color": "var(--bs-secondary)"},
                            **{"aria-hidden": "true"},
                        ),
                        html.P(
                            "Aucune donnée pour la période sélectionnée",
                            className="text-muted mt-3 mb-0",
                        ),
                        html.Small(
                            "Modifiez la période pour afficher les données",
                            className="text-muted",
                        ),
                    ],
                ),
            ]),
        ]),

        # Section Tableau - Réservations, Occupations, Nettoyage & Maintenance
        dbc.Card(className="mb-4", children=[
            dbc.CardHeader(className="d-flex align-items-center justify-content-between", children=[
                html.Div(className="d-flex align-items-center", children=[
                    html.I(
                        className="bi bi-table me-2",
                        style={"fontSize": "22px", "color": "var(--bs-primary)"},
                        **{"aria-hidden": "true"},
                    ),
                    html.Span("Tableau - Réservations, Occupations, Nettoyage & Maintenance", className="fw-bold"),
                    dbc.Badge(id="audit-count-badge", color="primary", className="ms-2", children="0"),
                ]),
                # Boutons export Excel + CSV
                html.Div(className="d-flex gap-2", children=[
                    dbc.Button(
                        [
                            html.I(
                                className="bi bi-file-earmark-excel me-1",
                                style={"fontSize": "18px"},
                                **{"aria-hidden": "true"},
                            ),
                            " Excel",
                        ],
                        id="btn-export-excel",
                        color="success",
                        size="sm",
                        className="fw-bold",
                    ),
                    dbc.Button(
                        [
                            html.I(
                                className="bi bi-filetype-csv me-1",
                                style={"fontSize": "18px"},
                                **{"aria-hidden": "true"},
                            ),
                            " CSV",
                        ],
                        id="btn-export-csv",
                        color="primary",
                        size="sm",
                        className="fw-bold",
                    ),
                    dcc.Download(id="download-excel"),
                    dcc.Download(id="download-csv"),
                ]),
            ]),
            dbc.CardBody(children=[
                # Barre de filtres
                html.Div(className="row g-2 mb-3", children=[
                    # Filtre Statut
                    html.Div(className="col-md-3 col-sm-6", children=[
                        html.Label("Statut", className="form-label fw-semibold small"),
                        dcc.Dropdown(
                            id="filter-statut",
                            options=[
                                {"label": "Tous", "value": ""},
                                {"label": "Active", "value": "active"},
                                {"label": "Terminée", "value": "terminee"},
                                {"label": "Annulée", "value": "annulee"},
                                {"label": "En cours", "value": "en_cours"},
                            ],
                            value="",
                            clearable=False,
                            className="dcc-dropdown",
                        ),
                    ]),
                    # Filtre Source (ajout nettoyage/maintenance)
                    html.Div(className="col-md-3 col-sm-6", children=[
                        html.Label("Source", className="form-label fw-semibold small"),
                        dcc.Dropdown(
                            id="filter-source",
                            options=[
                                {"label": "Toutes", "value": ""},
                                {"label": "Réservation", "value": "reservation"},
                                {"label": "Occupation", "value": "occupation"},
                                {"label": "Nettoyage", "value": "nettoyage"},
                                {"label": "Maintenance", "value": "maintenance"},
                            ],
                            value="",
                            clearable=False,
                            className="dcc-dropdown",
                        ),
                    ]),
                    # Filtre Chambre
                    html.Div(className="col-md-3 col-sm-6", children=[
                        html.Label("Chambre", className="form-label fw-semibold small"),
                        dcc.Dropdown(
                            id="filter-chambre",
                            options=[],
                            value="",
                            clearable=True,
                            placeholder="Toutes les chambres",
                            className="dcc-dropdown",
                        ),
                    ]),
                    # Filtre Client (recherche texte)
                    html.Div(className="col-md-3 col-sm-6", children=[
                        html.Label("Client", className="form-label fw-semibold small"),
                        dcc.Input(
                            id="filter-client",
                            type="text",
                            placeholder="Rechercher un client...",
                            className="form-control form-control-sm",
                            debounce=True,
                        ),
                    ]),
                ]),

                # Tableau des données
                html.Div(id="audit-table"),

                # Contrôles de pagination
                html.Div(className="d-flex align-items-center justify-content-center gap-3 mt-3", children=[
                    dbc.Button(
                        [
                            html.I(
                                className="bi bi-chevron-left",
                                style={"fontSize": "18px"},
                                **{"aria-hidden": "true"},
                            ),
                        ],
                        id="btn-prev-page",
                        color="outline-secondary",
                        size="sm",
                    ),
                    html.Span(
                        id="page-info",
                        className="fw-semibold small",
                        style={"minWidth": "120px", "textAlign": "center"},
                    ),
                    dbc.Button(
                        [
                            html.I(
                                className="bi bi-chevron-right",
                                style={"fontSize": "18px"},
                                **{"aria-hidden": "true"},
                            ),
                        ],
                        id="btn-next-page",
                        color="outline-secondary",
                        size="sm",
                    ),
                ]),

                # Stockage côté client pour la pagination et les données filtrées
                dcc.Store(id="audit-filtered-data"),
                dcc.Store(id="audit-current-page", data=1),
            ]),
        ]),
    ])


# ===================== CALLBACKS =====================

# ---------- 1. Mise à jour du diagramme de Gantt ----------

@dash.callback(
    Output("gantt-chart", "figure"),
    [
        Input("ops-date-range", "start_date"),
        Input("ops-date-range", "end_date"),
    ],
    prevent_initial_call=False,
)
def update_gantt_chart(start_date, end_date):
    """Met à jour le diagramme de Gantt en fonction de la période sélectionnée."""
    try:
        if not start_date or not end_date:
            start_date, end_date = get_m1_glissante_range()

        tasks = dashboard_db.get_gantt_data(start_date, end_date)

        if not tasks:
            fig = go.Figure()
            fig.update_layout(
                xaxis={"visible": False},
                yaxis={"visible": False},
                annotations=[],
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                height=200,
            )
            return fig

        fig = go.Figure()
        chambres = sorted(set(t["chambre"] for t in tasks),
                          key=lambda x: (len(x), x))

        for designation, couleur in GANTT_COLORS.items():
            taches_filtrees = [t for t in tasks if t["designation"] == designation]
            if not taches_filtrees:
                continue

            for t in taches_filtrees:
                tooltip_text = (
                    f"<b>Chambre :</b> {t['chambre']}<br>"
                    f"<b>Client :</b> {t.get('client', 'N/A')}<br>"
                    f"<b>Du :</b> {format_date_fr(t['start'])}<br>"
                    f"<b>Au :</b> {format_date_fr(t['end'])}<br>"
                    f"<b>Statut :</b> {get_statut_label(t.get('statut', ''))}"
                )

                start_dt = datetime.strptime(t["start"], "%Y-%m-%d")
                end_dt = datetime.strptime(t["end"], "%Y-%m-%d")
                width_ms = (end_dt - start_dt).total_seconds() * 1000
                width_ms = max(width_ms, 86400000)

                fig.add_trace(go.Bar(
                    name=designation,
                    orientation="h",
                    y=[t["chambre"]],
                    x=[width_ms],
                    base=[t["start"]],
                    marker_color=couleur,
                    hovertext=tooltip_text,
                    hoverinfo="text",
                    showlegend=False,
                    customdata=[designation],
                ))

        for designation, couleur in GANTT_COLORS.items():
            if any(t["designation"] == designation for t in tasks):
                fig.add_trace(go.Bar(
                    name=designation,
                    orientation="h",
                    y=[None],
                    x=[None],
                    marker_color=couleur,
                    showlegend=True,
                ))

        fig.update_layout(
            barmode="overlay",
            title={
                "text": "Occupation des chambres par période",
                "font": {"size": 16},
            },
            xaxis_title="Date",
            yaxis_title="Chambre",
            yaxis={"categoryorder": "array", "categoryarray": chambres},
            legend_title_text="Désignation",
            height=max(400, len(chambres) * 40 + 100),
            margin=dict(l=60, r=30, t=60, b=50),
            hovermode="closest",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_color="#2c3e50",
        )

        fig.update_xaxes(type="date", tickformat="%d/%m")
        return fig

    except Exception as e:
        logger.error("Erreur Gantt : %s", e)
        fig = go.Figure()
        fig.update_layout(title=f"Erreur lors du chargement du Gantt : {e}")
        return fig


# ---------- 1b. Toggle Gantt empty state ----------

@dash.callback(
    Output("gantt-empty-state", "style"),
    Input("gantt-chart", "figure"),
    prevent_initial_call=False,
)
def toggle_gantt_empty_state(figure):
    """Affiche ou masque l'état vide du diagramme de Gantt."""
    if figure and figure.get("data"):
        return {"display": "none"}
    return {"display": "flex"}


# ---------- 2. Mise à jour du tableau d'audit ----------

@dash.callback(
    [
        Output("audit-table", "children"),
        Output("audit-filtered-data", "data"),
        Output("page-info", "children"),
        Output("audit-current-page", "data"),
        Output("audit-count-badge", "children"),
    ],
    [
        Input("ops-date-range", "start_date"),
        Input("ops-date-range", "end_date"),
        Input("filter-statut", "value"),
        Input("filter-source", "value"),
        Input("filter-chambre", "value"),
        Input("filter-client", "value"),
        Input("btn-prev-page", "n_clicks"),
        Input("btn-next-page", "n_clicks"),
    ],
    [State("audit-current-page", "data")],
    prevent_initial_call=False,
)
def update_audit_table(start_date, end_date, filtre_statut, filtre_source,
                       filtre_chambre, filtre_client, prev_clicks, next_clicks, current_page):
    """Met à jour le tableau d'audit avec filtres et pagination."""
    try:
        triggered = callback_context.triggered_id if callback_context.triggered else None

        if not start_date or not end_date:
            start_date, end_date = get_m1_glissante_range()

        filtres = {}
        if filtre_statut:
            filtres["statut"] = filtre_statut
        if filtre_source:
            filtres["source"] = filtre_source
        if filtre_chambre:
            filtres["chambre"] = filtre_chambre
        if filtre_client:
            filtres["client"] = filtre_client

        data = dashboard_db.get_audit_data(start_date, end_date, filtres if filtres else None)

        if current_page is None:
            current_page = 1
        else:
            current_page = int(current_page)

        total_rows = len(data)
        total_pages = max(1, (total_rows + ROWS_PER_PAGE - 1) // ROWS_PER_PAGE)

        if triggered in ("ops-date-range", "filter-statut", "filter-source",
                         "filter-chambre", "filter-client", None):
            current_page = 1
        elif triggered == "btn-prev-page":
            current_page = max(1, current_page - 1)
        elif triggered == "btn-next-page":
            current_page = min(total_pages, current_page + 1)

        start_idx = (current_page - 1) * ROWS_PER_PAGE
        end_idx = start_idx + ROWS_PER_PAGE
        page_data = data[start_idx:end_idx]

        # Construction du tableau HTML
        table_header = html.Thead(html.Tr([
            html.Th("#", className="text-center"),
            html.Th(
                ["Source", html.I(className="bi bi-chevron-up sort-icon")],
                **{"data-sort": "source"}, className="sortable",
            ),
            html.Th(
                ["Chambre", html.I(className="bi bi-chevron-up sort-icon")],
                **{"data-sort": "chambre"}, className="sortable",
            ),
            html.Th(
                ["Type", html.I(className="bi bi-chevron-up sort-icon")],
                **{"data-sort": "type"}, className="sortable",
            ),
            html.Th(
                ["Client", html.I(className="bi bi-chevron-up sort-icon")],
                **{"data-sort": "client"}, className="sortable",
            ),
            html.Th("CIN", className="col-cin"),
            html.Th(
                ["Entrée", html.I(className="bi bi-chevron-up sort-icon")],
                **{"data-sort": "date_entree"}, className="sortable",
            ),
            html.Th(
                ["Sortie", html.I(className="bi bi-chevron-up sort-icon")],
                **{"data-sort": "date_sortie"}, className="sortable",
            ),
            html.Th(
                ["Statut", html.I(className="bi bi-chevron-up sort-icon")],
                **{"data-sort": "statut"}, className="sortable",
            ),
            html.Th("Paiement", className="col-paiement"),
            html.Th(
                ["Montant", html.I(className="bi bi-chevron-up sort-icon")],
                **{"data-sort": "montant"}, className="sortable col-montant",
            ),
            html.Th("Commentaire", className="text-center"),
            html.Th(
                ["Création", html.I(className="bi bi-chevron-up sort-icon")],
                **{"data-sort": "date_creation"}, className="sortable",
            ),
        ]))

        rows_html = []
        for i, row in enumerate(page_data):
            # Badge de statut
            statut_val = row.get("statut", "")
            if statut_val == "active":
                statut_badge = dbc.Badge("Active", color="primary", pill=True, className="small")
            elif statut_val == "en_cours":
                statut_badge = dbc.Badge("En cours", color="success", pill=True, className="small")
            elif statut_val == "terminee":
                statut_badge = dbc.Badge("Terminée", color="secondary", pill=True, className="small")
            elif statut_val == "annulee":
                statut_badge = dbc.Badge("Annulée", color="danger", pill=True, className="small")
            else:
                statut_badge = dbc.Badge(statut_val, color="light", pill=True, className="small text-dark")

            # Badge de source (avec nettoyage/maintenance)
            source_val = row.get("source", "")
            if source_val == "reservation":
                source_badge = dbc.Badge("Réservation", color="warning", pill=True, className="small text-dark")
            elif source_val == "occupation":
                source_badge = dbc.Badge("Occupation", color="info", pill=True, className="small")
            elif source_val == "nettoyage":
                source_badge = dbc.Badge("Nettoyage", color="primary", pill=True, className="small")
            elif source_val == "maintenance":
                source_badge = dbc.Badge("Maintenance", color="secondary", pill=True, className="small")
            elif source_val == "liberation_maintenance":
                source_badge = dbc.Badge("Fin maint./nett.", color="dark", pill=True, className="small")
            else:
                source_badge = dbc.Badge(source_val, color="light", pill=True, className="small text-dark")

            # Paiement
            paiement = row.get("paiement_confirme")
            if paiement is None:
                paiement_badge = dbc.Badge(
                    "\u2014", color="secondary", pill=True,
                    className="col-paiement small",
                    style={"minWidth": "110px"},
                )
            elif paiement == 1 or paiement is True:
                paiement_badge = dbc.Badge(
                    "Oui", color="success", pill=True,
                    className="col-paiement small",
                    style={"minWidth": "110px"},
                )
            else:
                paiement_badge = dbc.Badge(
                    "Non", color="danger", pill=True,
                    className="col-paiement small",
                    style={"minWidth": "110px"},
                )

            montant = row.get("montant", 0) or 0
            montant_text = formater_montant(montant)

            date_sortie = row.get("date_sortie") or ""
            date_sortie_display = format_date_fr(date_sortie) if date_sortie else "\u2014"

            # Commentaire (pour nettoyage/maintenance)
            commentaire = row.get("etat_commentaire", "")
            commentaire_text = commentaire[:50] + "..." if len(commentaire) > 50 else commentaire

            rows_html.append(html.Tr([
                html.Td(start_idx + i + 1, className="text-center text-muted small"),
                html.Td(source_badge),
                html.Td(row.get("numero", ""), className="fw-semibold"),
                html.Td(row.get("type", "")),
                html.Td(row.get("client_nom", "")),
                html.Td(row.get("client_cin", ""), className="col-cin text-muted small"),
                html.Td(format_date_fr(row.get("date_entree", ""))),
                html.Td(date_sortie_display if date_sortie_display != "\u2014" else html.Span("\u2014", className="text-muted")),
                html.Td(statut_badge),
                html.Td(paiement_badge),
                html.Td(montant_text, className="col-montant text-end"),
                html.Td(commentaire_text, className="text-muted small", style={"maxWidth": "150px", "overflow": "hidden", "textOverflow": "ellipsis", "whiteSpace": "nowrap"}),
                html.Td(format_date_fr(row.get("date_creation", "")), className="text-muted small"),
            ]))

        table_body = html.Tbody(rows_html) if rows_html else html.Tbody(
            html.Tr(html.Td("Aucun enregistrement trouvé.", colSpan=13, className="text-center text-muted py-4"))
        )

        table = dbc.Table(
            [table_header, table_body],
            bordered=True,
            hover=True,
            responsive=True,
            size="sm",
            className="mb-0",
        )

        if total_rows == 0:
            page_info_text = "Aucun résultat"
        else:
            page_info_text = f"Page {current_page} / {total_pages} \u2014 {total_rows} enregistrement(s)"

        return table, data, page_info_text, current_page, str(total_rows)

    except Exception as e:
        logger.error("Erreur audit : %s", e)
        error_table = dbc.Table(
            html.Tbody(html.Tr(html.Td(
                f"Erreur lors du chargement : {e}", colSpan=13, className="text-center text-danger py-4"
            ))),
            bordered=True, hover=True, responsive=True, size="sm",
        )
        return error_table, [], "Erreur", 1, "0"


# ---------- 3. Export Excel ----------

@dash.callback(
    Output("download-excel", "data"),
    Input("btn-export-excel", "n_clicks"),
    State("audit-filtered-data", "data"),
    prevent_initial_call=True,
)
def export_excel(n_clicks, filtered_data):
    """Exporte les données d'audit filtrées au format Excel."""
    try:
        if not n_clicks:
            return dash.no_update

        if not filtered_data:
            return dash.no_update

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Audit Hotel"

        # Styles Excel
        header_font = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
        header_fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        montant_alignment = Alignment(horizontal="right", vertical="center")
        thin_border = Border(
            left=Side(style="thin", color="D5D8DC"),
            right=Side(style="thin", color="D5D8DC"),
            top=Side(style="thin", color="D5D8DC"),
            bottom=Side(style="thin", color="D5D8DC"),
        )
        montant_font = Font(name="Calibri", size=11)
        even_row_fill = PatternFill(start_color="EBF5FB", end_color="EBF5FB", fill_type="solid")

        # En-têtes de colonnes (ajout Commentaire)
        headers = [
            "#", "Source", "Chambre", "Type", "Client", "CIN",
            "Date Entree", "Date Sortie", "Statut", "Paiement", "Montant (Ar)", "Commentaire", "Date Creation"
        ]
        for col_idx, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = thin_border

        # Remplissage des données
        for row_idx, row in enumerate(filtered_data, 2):
            ws.cell(row=row_idx, column=1, value=row_idx - 1).border = thin_border
            ws.cell(row=row_idx, column=2, value=get_source_label(row.get("source", ""))).border = thin_border
            ws.cell(row=row_idx, column=3, value=row.get("numero", "")).border = thin_border
            ws.cell(row=row_idx, column=4, value=row.get("type", "")).border = thin_border
            ws.cell(row=row_idx, column=5, value=row.get("client_nom", "")).border = thin_border
            ws.cell(row=row_idx, column=6, value=row.get("client_cin", "")).border = thin_border
            ws.cell(row=row_idx, column=7, value=format_date_fr(row.get("date_entree", ""))).border = thin_border
            date_sortie = row.get("date_sortie") or ""
            ws.cell(row=row_idx, column=8, value=format_date_fr(date_sortie)).border = thin_border
            ws.cell(row=row_idx, column=9, value=get_statut_label(row.get("statut", ""))).border = thin_border
            paiement = row.get("paiement_confirme")
            if paiement is None:
                paiement_text = "N/A"
            elif paiement == 1 or paiement is True:
                paiement_text = "Oui"
            else:
                paiement_text = "Non"
            ws.cell(row=row_idx, column=10, value=paiement_text).border = thin_border
            montant = row.get("montant", 0) or 0
            cell_montant = ws.cell(row=row_idx, column=11, value=float(montant))
            cell_montant.number_format = '# ##0" Ar"'
            cell_montant.font = montant_font
            cell_montant.alignment = montant_alignment
            cell_montant.border = thin_border
            # Commentaire (nettoyage/maintenance)
            ws.cell(row=row_idx, column=12, value=row.get("etat_commentaire", "")).border = thin_border
            ws.cell(row=row_idx, column=13, value=format_date_fr(row.get("date_creation", ""))).border = thin_border

            if row_idx % 2 == 0:
                for col_idx in range(1, 14):
                    ws.cell(row=row_idx, column=col_idx).fill = even_row_fill

        largeurs = [5, 18, 10, 12, 22, 12, 14, 14, 12, 10, 16, 30, 20]
        for col_idx, width in enumerate(largeurs, 1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = width

        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:M{len(filtered_data) + 1}"

        output = io.BytesIO()
        wb.save(output)
        output.seek(0)

        nom_fichier = f"audit_hotel_{datetime.today().strftime('%Y%m%d_%H%M')}.xlsx"

        return dcc.send_bytes(output.getvalue(), filename=nom_fichier)

    except Exception as e:
        logger.error("Erreur export Excel : %s", e)
        return dash.no_update


# ---------- 3b. Export CSV (avec visibilité entrée/sortie nettoyage/maintenance) ----------

@dash.callback(
    Output("download-csv", "data"),
    Input("btn-export-csv", "n_clicks"),
    State("audit-filtered-data", "data"),
    prevent_initial_call=True,
)
def export_csv(n_clicks, filtered_data):
    """Exporte les données d'audit filtrées au format CSV.
    Inclut la visibilité sur les entrées/sorties de nettoyage et maintenance."""
    try:
        if not n_clicks:
            return dash.no_update

        if not filtered_data:
            return dash.no_update

        output = io.StringIO()
        writer = csv.writer(output, delimiter=';', quoting=csv.QUOTE_MINIMAL)

        # En-têtes CSV
        headers = [
            "Source", "Chambre", "Type", "Client", "CIN",
            "Date Entree", "Date Sortie", "Statut", "Paiement",
            "Montant (Ar)", "Commentaire", "Date Creation"
        ]
        writer.writerow(headers)

        # Données
        for row in filtered_data:
            paiement = row.get("paiement_confirme")
            if paiement is None:
                paiement_text = "N/A"
            elif paiement == 1 or paiement is True:
                paiement_text = "Oui"
            else:
                paiement_text = "Non"

            montant = row.get("montant", 0) or 0
            date_sortie = row.get("date_sortie") or ""

            writer.writerow([
                get_source_label(row.get("source", "")),
                row.get("numero", ""),
                row.get("type", ""),
                row.get("client_nom", ""),
                row.get("client_cin", ""),
                format_date_fr(row.get("date_entree", "")),
                format_date_fr(date_sortie),
                get_statut_label(row.get("statut", "")),
                paiement_text,
                float(montant),
                row.get("etat_commentaire", ""),
                format_date_fr(row.get("date_creation", "")),
            ])

        csv_content = output.getvalue()
        output.close()

        nom_fichier = f"audit_hotel_{datetime.today().strftime('%Y%m%d_%H%M')}.csv"

        return dcc.send_string(csv_content, filename=nom_fichier, type="text/csv")

    except Exception as e:
        logger.error("Erreur export CSV : %s", e)
        return dash.no_update


# ---------- 4. Mise à jour du filtre Chambre ----------

@dash.callback(
    Output("filter-chambre", "options"),
    Input("ops-date-range", "start_date"),
    prevent_initial_call=False,
)
def update_filter_chambres(start_date):
    """Met à jour la liste déroulante des chambres disponibles dans le filtre."""
    try:
        chambres = db.get_all_chambres()
        options = [{"label": "Toutes les chambres", "value": ""}]
        for c in chambres:
            options.append({
                "label": f"Chambre {c['numero']} ({c['type']})",
                "value": c["numero"],
            })
        return options

    except Exception as e:
        logger.error("Erreur filtre chambres : %s", e)
        return [{"label": "Toutes les chambres", "value": ""}]


# ---------- 5. Pagination : page précédente ----------

@dash.callback(
    Output("audit-current-page", "data", allow_duplicate=True),
    Input("btn-prev-page", "n_clicks"),
    State("audit-current-page", "data"),
    prevent_initial_call=True,
)
def prev_page(n_clicks, current_page):
    """Décrémente le numéro de page courant (page précédente)."""
    try:
        if not n_clicks:
            return dash.no_update
        page = int(current_page) if current_page else 1
        return max(1, page - 1)
    except Exception as e:
        logger.error("Erreur pagination : %s", e)
        return current_page


# ---------- 6. Pagination : page suivante ----------

@dash.callback(
    Output("audit-current-page", "data", allow_duplicate=True),
    Input("btn-next-page", "n_clicks"),
    State("audit-current-page", "data"),
    prevent_initial_call=True,
)
def next_page(n_clicks, current_page):
    """Incrémente le numéro de page courant (page suivante)."""
    try:
        if not n_clicks:
            return dash.no_update
        page = int(current_page) if current_page else 1
        return page + 1  # Le plafond est géré dans update_audit_table
    except Exception as e:
        logger.error("Erreur pagination : %s", e)
        return current_page


# ---------- 7. Raccourcis de date (M-1 Glissante, Aujourd'hui, Ce mois) ----------

@dash.callback(
    Output("ops-date-range", "start_date", allow_duplicate=True),
    Output("ops-date-range", "end_date", allow_duplicate=True),
    Input("ops-btn-m1", "n_clicks"),
    Input("ops-btn-m1-glissante", "n_clicks"),
    Input("ops-btn-today", "n_clicks"),
    Input("ops-btn-this-month", "n_clicks"),
    prevent_initial_call=True,
)
def ops_date_shortcuts(m1_clicks, m1_glissante_clicks, today_clicks, month_clicks):
    """Met à jour les dates selon le raccourci sélectionné sur la page Tableau."""
    try:
        triggered = callback_context.triggered[0]["prop_id"]
        today = datetime.today()

        if triggered == "ops-btn-m1.n_clicks":
            # M-1 (mois précédent complet)
            start, end = get_m1_range()
            return start, end
        elif triggered == "ops-btn-m1-glissante.n_clicks":
            # M-1 Glissante (aujourd'hui - 30 jours à aujourd'hui)
            start, end = get_m1_glissante_range()
            return start, end
        elif triggered == "ops-btn-today.n_clicks":
            d = today.strftime("%Y-%m-%d")
            return d, d
        elif triggered == "ops-btn-this-month.n_clicks":
            premier = today.replace(day=1)
            return premier.strftime("%Y-%m-%d"), today.strftime("%Y-%m-%d")

        return dash.no_update, dash.no_update
    except Exception as e:
        logger.error("Erreur ops_date_shortcuts : %s", e)
        return dash.no_update, dash.no_update


# ---------- 8. Synchronisation des dates entre pages ----------

@dash.callback(
    Output("global-date-range", "data", allow_duplicate=True),
    Input("ops-date-range", "start_date"),
    Input("ops-date-range", "end_date"),
    prevent_initial_call=True,
)
def sync_ops_to_global(start_date, end_date):
    """Écrit les dates de la page Opérations dans le store global pour synchronisation."""
    try:
        return {"start_date": start_date, "end_date": end_date, "source": "operations"}
    except Exception as e:
        logger.error("Erreur sync_ops_to_global : %s", e)
        return dash.no_update


@dash.callback(
    Output("ops-date-range", "start_date", allow_duplicate=True),
    Output("ops-date-range", "end_date", allow_duplicate=True),
    Input("global-date-range", "data"),
    prevent_initial_call=True,
)
def sync_global_to_ops(global_data):
    """Lit les dates du store global et met à jour la page Opérations
    si la modification provient d'une autre page."""
    try:
        if not global_data or not global_data.get("start_date"):
            return dash.no_update, dash.no_update
        # Ne pas mettre à jour si la source est la page Opérations elle-même
        if global_data.get("source") == "operations":
            return dash.no_update, dash.no_update
        return global_data["start_date"], global_data["end_date"]
    except Exception as e:
        logger.error("Erreur sync_global_to_ops : %s", e)
        return dash.no_update, dash.no_update
