"""
pages/actions.py - Page Réception de l'application hôtelière
Gère les réservations, check-in, libération, annulation, maintenance et nettoyage.
6 onglets + section commune (arrivées/départs, tables, toast, modals).
Tous les callbacks incluent try/except + logging + vérification auth_state.

Refactored: DashIconify → Bootstrap Icons, emoji → Bootstrap Icons,
form-block layout, nav-pills tabs, modal-confirm, empty-state,
col-montant/col-cin/col-paiement/col-action table columns.
"""

from __future__ import annotations

import dash
from dash import html, dcc, Input, Output, State, callback_context, ALL, MATCH
import dash_bootstrap_components as dbc
import sys
import os
import logging
import csv
import io
from datetime import datetime, timedelta

# Ajout du répertoire parent pour les imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import db
import dashboard_db
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

# Utilisation de dash.callback au lieu de app.callback pour éviter l'import circulaire

# Configuration du logger
logger = logging.getLogger(__name__)

# Enregistrement de la page
dash.register_page(__name__, path="/actions", name="Réception")


# ===================== HELPER: Bootstrap Icon =====================

def bi(icon_name, size=16, **kwargs):
    """Shorthand for a Bootstrap Icon <i> element."""
    extra_style = kwargs.pop("style", {})
    merged_style = {"fontSize": f"{size}px", "marginRight": "0", **extra_style}
    return html.I(
        className=f"bi bi-{icon_name}",
        style=merged_style,
        **kwargs,
    )


# ===================== CONSTANTES COULEURS =====================
COULEUR_LIBRE = "#27ae60"
COULEUR_OCCUPEE = "#e74c3c"
COULEUR_RESERVEE = "#f39c12"
COULEUR_MAINTENANCE = "#95a5a6"
COULEUR_NETTOYAGE = "#3498db"

ETAT_COULEURS = {
    "libre": COULEUR_LIBRE,
    "occupee": COULEUR_OCCUPEE,
    "reservee": COULEUR_RESERVEE,
    "maintenance": COULEUR_MAINTENANCE,
    "nettoyage": COULEUR_NETTOYAGE,
}

ETAT_LABELS = {
    "libre": "Libre",
    "occupee": "Occupée",
    "reservee": "Réservée",
    "maintenance": "Maintenance",
    "nettoyage": "Nettoyage",
}


# ===================== FONCTIONS UTILITAIRES =====================

def formater_montant(valeur):
    """Formate un montant en Ariary avec séparateur d'espace."""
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


def badge_etat(etat):
    """Retourne un badge coloré pour l'état d'une chambre."""
    couleur = ETAT_COULEURS.get(etat, "#999999")
    label = ETAT_LABELS.get(etat, etat)
    return html.Span(
        label,
        style={
            "backgroundColor": couleur,
            "color": "white",
            "padding": "2px 10px",
            "borderRadius": "12px",
            "fontSize": "0.8em",
            "fontWeight": "bold",
        },
    )


def verifier_auth(auth_state):
    """Vérifie si l'utilisateur est authentifié. Retourne le nom d'utilisateur ou None."""
    if not auth_state or not isinstance(auth_state, dict):
        return None
    if not auth_state.get("authenticated"):
        return None
    return auth_state.get("username", "system")


def empty_state(icon_name, title, subtitle=""):
    """Retourne un div .empty-state avec icône Bootstrap, titre et sous-titre."""
    return html.Div(
        className="empty-state",
        children=[
            bi(icon_name, size=48, style={"marginRight": "0"}),
            html.Div(title, className="empty-title"),
            html.Div(subtitle, className="empty-subtitle") if subtitle else None,
        ],
    )


# ===================== ONGLET 1 - RÉSERVATION =====================

def tab_reservation():
    """Onglet Réservation : formulaire complet avec détection de chevauchement."""
    return dbc.Tab(
        label="Réservation",
        tab_id="tab-reservation",
        children=[
            dbc.Card([
                dbc.CardHeader(html.H5([
                    bi("calendar-plus", size=20, style={"marginRight": "8px"}),
                    "Créer une réservation",
                    html.Button(
                        bi("question-circle", size=18),
                        id="btn-help-reservation",
                        className="btn btn-link btn-sm float-end text-muted",
                        style={"padding": "0", "border": "none"},
                        n_clicks=0,
                    ),
                ])),
                dbc.CardBody([
                    # Alerte chevauchement
                    html.Div(id="res-chevauchement-alert", style={"marginBottom": "10px"}),

                    # Block 1: Chambre | Type | Prix estimé
                    html.Div(className="form-block", children=[
                        html.Div("Chambre & Tarif", className="form-block-title"),
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Chambre *"),
                                dcc.Dropdown(
                                    id="res-chambre",
                                    placeholder="Sélectionner une chambre...",
                                    clearable=True,
                                    style={"width": "100%"},
                                ),
                            ], md=4),
                            dbc.Col([
                                dbc.Label("Client *"),
                                dbc.Input(
                                    id="res-client",
                                    placeholder="Nom du client",
                                    type="text",
                                    style={"height": "var(--input-height)"},
                                ),
                            ], md=4),
                            dbc.Col([
                                dbc.Label("CIN"),
                                dbc.Input(
                                    id="res-cin",
                                    placeholder="Numéro CIN",
                                    type="text",
                                    style={"height": "var(--input-height)"},
                                ),
                            ], md=4),
                        ], className="mb-3"),
                    ]),

                    # Block 2: Client | CIN  (merged into Block 1 above per spec)
                    # Block 3: Dates | Durée | Montant
                    html.Div(className="form-block", children=[
                        html.Div("Dates & Montant", className="form-block-title"),
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Date d'entrée *"),
                                dcc.DatePickerSingle(
                                    id="res-date-entree",
                                    display_format="DD/MM/YYYY",
                                    placeholder="Date d'entrée",
                                    style={"width": "100%"},
                                    min_date_allowed=datetime.today().strftime("%Y-%m-%d"),
                                ),
                            ], md=4),
                            dbc.Col([
                                dbc.Label("Date de sortie *"),
                                dcc.DatePickerSingle(
                                    id="res-date-sortie",
                                    display_format="DD/MM/YYYY",
                                    placeholder="Date de sortie",
                                    style={"width": "100%"},
                                    min_date_allowed=datetime.today().strftime("%Y-%m-%d"),
                                ),
                            ], md=4),
                            dbc.Col([
                                dbc.Label("Montant estimé"),
                                html.Div([
                                    html.Span(id="res-montant-estime", style={
                                        "fontWeight": "bold",
                                        "fontSize": "1.1em",
                                        "color": "#2c3e50",
                                    }),
                                    html.I(
                                        className="bi bi-info-circle",
                                        id="res-montant-tooltip-icon",
                                        style={
                                            "fontSize": "16px",
                                            "marginLeft": "5px",
                                            "cursor": "pointer",
                                            "color": "#3498db",
                                        },
                                    ),
                                ]),
                                dbc.Tooltip(
                                    "Montant calculé automatiquement = prix de la chambre × nombre de nuits",
                                    target="res-montant-tooltip-icon",
                                    placement="right",
                                ),
                            ], md=4),
                        ], className="mb-3"),
                    ]),

                    # Block 4: Paiement checkbox | Bouton action
                    html.Div(className="form-block", children=[
                        html.Div("Paiement & Validation", className="form-block-title"),
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Montant (Ar)"),
                                dbc.Input(
                                    id="res-montant",
                                    type="number",
                                    placeholder="Montant",
                                    style={"height": "var(--input-height)"},
                                ),
                                html.Div(id="res-montant-warning", style={"marginTop": "5px"}),
                            ], md=4),
                            dbc.Col([
                                dbc.Label("Paiement"),
                                dbc.Checklist(
                                    id="res-paiement",
                                    options=[{"label": "Paiement confirmé", "value": "confirmed"}],
                                    value=[],
                                    style={"marginTop": "10px"},
                                ),
                            ], md=4),
                            dbc.Col([
                                html.Div(style={"marginTop": "28px"}, children=[
                                    dbc.Button(
                                        [
                                            bi("check-lg", size=16, style={"marginRight": "5px"}),
                                            "Créer la réservation",
                                        ],
                                        id="btn-creer-reservation",
                                        color="success",
                                        className="btn-action-primary",
                                    ),
                                ]),
                            ], md=4),
                        ]),
                    ]),
                ]),
            ], className="mb-3"),
        ],
    )


# ===================== ONGLET 2 - CHECK-IN DIRECT =====================

def tab_checkin():
    """Onglet Check-in Direct : pour les clients sans réservation."""
    return dbc.Tab(
        label="Check-in Direct",
        tab_id="tab-checkin",
        children=[
            # Bannière d'information
            dbc.Alert(
                [
                    bi("info-circle", size=18, style={"marginRight": "8px"}),
                    "Utilisez ce formulaire uniquement pour les clients sans réservation préalable.",
                ],
                color="info",
                className="mb-3",
            ),
            dbc.Card([
                dbc.CardHeader(html.H5([
                    bi("box-arrow-in-right", size=20, style={"marginRight": "8px"}),
                    "Check-in direct (sans réservation)",
                    html.Button(
                        bi("question-circle", size=18),
                        id="btn-help-checkin",
                        className="btn btn-link btn-sm float-end text-muted",
                        style={"padding": "0", "border": "none"},
                        n_clicks=0,
                    ),
                ])),
                dbc.CardBody([
                    # Block 1: Chambre
                    html.Div(className="form-block", children=[
                        html.Div("Chambre", className="form-block-title"),
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Chambre *"),
                                dcc.Dropdown(
                                    id="cin-chambre",
                                    placeholder="Sélectionner une chambre...",
                                    clearable=True,
                                    style={"width": "100%"},
                                ),
                            ], md=4),
                            dbc.Col([
                                dbc.Label("Client *"),
                                dbc.Input(
                                    id="cin-client",
                                    placeholder="Nom du client",
                                    type="text",
                                    style={"height": "var(--input-height)"},
                                ),
                            ], md=4),
                            dbc.Col([
                                dbc.Label("CIN *"),
                                dbc.Input(
                                    id="cin-cin",
                                    placeholder="Numéro CIN (min. 5 car.)",
                                    type="text",
                                    style={"height": "var(--input-height)"},
                                ),
                                html.Div(id="cin-cin-feedback", style={"fontSize": "0.85em"}),
                            ], md=4),
                        ], className="mb-3"),
                    ]),

                    # Block 2: Dates & Montant
                    html.Div(className="form-block", children=[
                        html.Div("Dates & Montant", className="form-block-title"),
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Date d'entrée *"),
                                dcc.DatePickerSingle(
                                    id="cin-date-entree",
                                    display_format="DD/MM/YYYY",
                                    placeholder="Date d'entrée",
                                    style={"width": "100%"},
                                    date=datetime.today().strftime("%Y-%m-%d"),
                                ),
                            ], md=3),
                            dbc.Col([
                                dbc.Label("Durée (nuits) *"),
                                dbc.Input(
                                    id="cin-nuits",
                                    type="number",
                                    placeholder="Nombre de nuits",
                                    value=1,
                                    min=1,
                                    style={"height": "var(--input-height)"},
                                ),
                            ], md=2),
                            dbc.Col([
                                dbc.Label("Date de sortie estimée"),
                                dbc.Input(
                                    id="cin-date-sortie-estimee",
                                    type="text",
                                    disabled=True,
                                    style={"backgroundColor": "#f0f0f0", "height": "var(--input-height)"},
                                ),
                            ], md=3),
                            dbc.Col([
                                dbc.Label("Montant (Ar)"),
                                dbc.Input(
                                    id="cin-montant",
                                    type="number",
                                    placeholder="Montant",
                                    style={"height": "var(--input-height)"},
                                ),
                            ], md=2),
                            dbc.Col([
                                html.Div(style={"marginTop": "28px"}, children=[
                                    dbc.Button(
                                        [
                                            bi("check-lg", size=16, style={"marginRight": "5px"}),
                                            "Check-in",
                                        ],
                                        id="btn-checkin-direct",
                                        color="primary",
                                        className="btn-action-primary",
                                    ),
                                ]),
                            ], md=2),
                        ]),
                    ]),
                ]),
            ], className="mb-3"),
        ],
    )


# ===================== ONGLET 3 - LIBÉRER CHAMBRE =====================

def tab_liberer():
    """Onglet Libérer Chambre : check-out."""
    return dbc.Tab(
        label="Libérer Chambre",
        tab_id="tab-liberer",
        children=[
            dbc.Card([
                dbc.CardHeader(html.H5([
                    bi("door-open", size=20, style={"marginRight": "8px"}),
                    "Libérer une chambre (Check-out)",
                    html.Button(
                        bi("question-circle", size=18),
                        id="btn-help-liberer",
                        className="btn btn-link btn-sm float-end text-muted",
                        style={"padding": "0", "border": "none"},
                        n_clicks=0,
                    ),
                ])),
                dbc.CardBody([
                    html.Div(className="form-block", children=[
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Chambre occupée *"),
                                dcc.Dropdown(
                                    id="liberer-chambre",
                                    placeholder="Sélectionner une chambre occupée...",
                                    clearable=True,
                                    style={"width": "100%"},
                                ),
                            ], md=6),
                            dbc.Col([
                                html.Div(id="liberer-info", style={"marginTop": "30px"}),
                            ], md=3),
                            dbc.Col([
                                html.Div(style={"marginTop": "28px"}, children=[
                                    dbc.Button(
                                        [
                                            bi("door-open", size=16, style={"marginRight": "5px"}),
                                            "Libérer la chambre",
                                        ],
                                        id="btn-liberer",
                                        color="danger",
                                        className="btn-action-primary",
                                    ),
                                ]),
                            ], md=3),
                        ]),
                    ]),
                ]),
            ], className="mb-3"),

            # Modal de confirmation (destructive → .modal-confirm)
            dbc.Modal([
                dbc.ModalHeader(dbc.ModalTitle([
                    bi("exclamation-triangle", size=20, style={"marginRight": "8px"}),
                    "Confirmer la libération",
                ])),
                dbc.ModalBody(id="modal-liberer-body", children=""),
                dbc.ModalFooter([
                    dbc.Button("Annuler", id="btn-modal-liberer-cancel", className="ms-auto", color="secondary"),
                    dbc.Button(
                        [
                            bi("door-open", size=14, style={"marginRight": "5px"}),
                            "Confirmer la libération",
                        ],
                        id="btn-modal-liberer-confirm",
                        color="danger",
                        className="btn-confirm",
                    ),
                ]),
            ], id="modal-liberer-confirm", is_open=False, centered=True, className="modal-confirm"),
        ],
    )


# ===================== ONGLET 4 - ANNULER RÉSERVATION =====================

def tab_annuler():
    """Onglet Annuler Réservation."""
    return dbc.Tab(
        label="Annuler Réservation",
        tab_id="tab-annuler",
        children=[
            dbc.Card([
                dbc.CardHeader(html.H5([
                    bi("calendar2-x", size=20, style={"marginRight": "8px"}),
                    "Annuler une réservation",
                    html.Button(
                        bi("question-circle", size=18),
                        id="btn-help-annuler",
                        className="btn btn-link btn-sm float-end text-muted",
                        style={"padding": "0", "border": "none"},
                        n_clicks=0,
                    ),
                ])),
                dbc.CardBody([
                    html.Div(className="form-block", children=[
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Réservation active *"),
                                dcc.Dropdown(
                                    id="annuler-reservation",
                                    placeholder="Sélectionner une réservation...",
                                    clearable=True,
                                    style={"width": "100%"},
                                ),
                            ], md=6),
                            dbc.Col([
                                html.Div(id="annuler-info", style={"marginTop": "30px"}),
                            ], md=3),
                            dbc.Col([
                                html.Div(style={"marginTop": "28px"}, children=[
                                    dbc.Button(
                                        [
                                            bi("calendar2-x", size=16, style={"marginRight": "5px"}),
                                            "Annuler la réservation",
                                        ],
                                        id="btn-annuler",
                                        color="warning",
                                        className="btn-action-primary",
                                    ),
                                ]),
                            ], md=3),
                        ]),
                    ]),
                ]),
            ], className="mb-3"),

            # Modal de confirmation (destructive → .modal-confirm)
            dbc.Modal([
                dbc.ModalHeader(dbc.ModalTitle([
                    bi("exclamation-triangle", size=20, style={"marginRight": "8px"}),
                    "Confirmer l'annulation",
                ])),
                dbc.ModalBody(id="modal-annuler-body", children=""),
                dbc.ModalFooter([
                    dbc.Button("Annuler", id="btn-modal-annuler-cancel", className="ms-auto", color="secondary"),
                    dbc.Button(
                        [
                            bi("calendar2-x", size=14, style={"marginRight": "5px"}),
                            "Confirmer l'annulation",
                        ],
                        id="btn-modal-annuler-confirm",
                        color="danger",
                        className="btn-confirm",
                    ),
                ]),
            ], id="modal-annuler-confirm", is_open=False, centered=True, className="modal-confirm"),
        ],
    )


# ===================== ONGLET 5 - MAINTENANCE =====================

def tab_maintenance():
    """Onglet Maintenance : mise en maintenance et retour à libre."""
    return dbc.Tab(
        label="Maintenance",
        tab_id="tab-maintenance",
        children=[
            dbc.Card([
                dbc.CardHeader(html.H5([
                    bi("tools", size=20, style={"marginRight": "8px"}),
                    "Mettre une chambre en maintenance",
                    html.Button(
                        bi("question-circle", size=18),
                        id="btn-help-maintenance",
                        className="btn btn-link btn-sm float-end text-muted",
                        style={"padding": "0", "border": "none"},
                        n_clicks=0,
                    ),
                ])),
                dbc.CardBody([
                    html.Div(className="form-block", children=[
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Chambre *"),
                                dcc.Dropdown(
                                    id="maint-chambre",
                                    placeholder="Sélectionner une chambre...",
                                    clearable=True,
                                    style={"width": "100%"},
                                ),
                            ], md=4),
                            dbc.Col([
                                dbc.Label("Commentaire (max 200 car.)"),
                                dbc.Textarea(
                                    id="maint-commentaire",
                                    placeholder="Raison de la maintenance...",
                                    maxLength=200,
                                    style={"height": "80px"},
                                ),
                            ], md=4),
                            dbc.Col([
                                html.Div(style={"marginTop": "28px"}, children=[
                                    dbc.Button(
                                        [
                                            bi("tools", size=16, style={"marginRight": "5px"}),
                                            "Mettre en maintenance",
                                        ],
                                        id="btn-maintenance",
                                        color="secondary",
                                        className="btn-action-primary mb-2",
                                    ),
                                    dbc.Button(
                                        [
                                            bi("arrow-left", size=16, style={"marginRight": "5px"}),
                                            "Retour à libre",
                                        ],
                                        id="btn-retour-libre-maint",
                                        color="success",
                                        className="btn-action-primary",
                                        outline=True,
                                    ),
                                ]),
                            ], md=4),
                        ]),
                    ]),
                ]),
            ], className="mb-3"),

            # Liste des chambres en maintenance
            html.H6([
                bi("tools", size=16, style={"marginRight": "5px"}),
                "Chambres en maintenance",
            ], className="mt-3 mb-2"),
            html.Div(id="maint-liste", children=[]),
        ],
    )


# ===================== ONGLET 6 - NETTOYAGE =====================

def tab_nettoyage():
    """Onglet Nettoyage : mise en nettoyage et retour à libre."""
    return dbc.Tab(
        label="Nettoyage",
        tab_id="tab-nettoyage",
        children=[
            dbc.Card([
                dbc.CardHeader(html.H5([
                    bi("stars", size=20, style={"marginRight": "8px"}),
                    "Mettre une chambre en nettoyage",
                    html.Button(
                        bi("question-circle", size=18),
                        id="btn-help-nettoyage",
                        className="btn btn-link btn-sm float-end text-muted",
                        style={"padding": "0", "border": "none"},
                        n_clicks=0,
                    ),
                ])),
                dbc.CardBody([
                    html.Div(className="form-block", children=[
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Chambre *"),
                                dcc.Dropdown(
                                    id="net-chambre",
                                    placeholder="Sélectionner une chambre...",
                                    clearable=True,
                                    style={"width": "100%"},
                                ),
                            ], md=4),
                            dbc.Col([
                                dbc.Label("Commentaire (max 200 car.)"),
                                dbc.Textarea(
                                    id="net-commentaire",
                                    placeholder="Détails du nettoyage...",
                                    maxLength=200,
                                    style={"height": "80px"},
                                ),
                            ], md=4),
                            dbc.Col([
                                html.Div(style={"marginTop": "28px"}, children=[
                                    dbc.Button(
                                        [
                                            bi("stars", size=16, style={"marginRight": "5px"}),
                                            "Mettre en nettoyage",
                                        ],
                                        id="btn-nettoyage",
                                        color="info",
                                        className="btn-action-primary mb-2",
                                    ),
                                    dbc.Button(
                                        [
                                            bi("arrow-left", size=16, style={"marginRight": "5px"}),
                                            "Retour à libre",
                                        ],
                                        id="btn-retour-libre-net",
                                        color="success",
                                        className="btn-action-primary",
                                        outline=True,
                                    ),
                                ]),
                            ], md=4),
                        ]),
                    ]),
                ]),
            ], className="mb-3"),

            # Liste des chambres en nettoyage
            html.H6([
                bi("stars", size=16, style={"marginRight": "5px"}),
                "Chambres en nettoyage",
            ], className="mt-3 mb-2"),
            html.Div(id="net-liste", children=[]),
        ],
    )


# ===================== SECTION COMMUNE =====================

def section_arrivees_departs():
    """Cartes Arrivées du jour / Départs du jour."""
    return dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader(html.H6([
                    bi("box-arrow-in-right", size=16, style={"marginRight": "5px", "color": COULEUR_LIBRE}),
                    "Arrivées du jour",
                ], className="mb-0")),
                dbc.CardBody(id="arrivees-card", children=[
                    html.P("Chargement...", className="text-muted"),
                ]),
            ], color="success", outline=True),
        ], md=6),
        dbc.Col([
            dbc.Card([
                dbc.CardHeader(html.H6([
                    bi("box-arrow-right", size=16, style={"marginRight": "5px", "color": COULEUR_OCCUPEE}),
                    "Départs du jour",
                ], className="mb-0")),
                dbc.CardBody(id="departs-card", children=[
                    html.P("Chargement...", className="text-muted"),
                ]),
            ], color="danger", outline=True),
        ], md=6),
    ], className="mb-4")


def section_reservations_table():
    """Table des réservations actives avec recherche, check-in rapide et export CSV/XLSX."""
    return dbc.Card([
        dbc.CardHeader(html.Div(className="d-flex align-items-center justify-content-between", children=[
            html.H5([
                bi("calendar2-check", size=18, style={"marginRight": "8px"}),
                "Réservations actives",
            ], className="mb-0"),
            html.Div(className="d-flex gap-2", children=[
                dbc.Button(
                    [
                        html.I(className="bi bi-file-earmark-excel me-1",
                               style={"fontSize": "16px"},
                               **{"aria-hidden": "true"}),
                        " XLSX",
                    ],
                    id="btn-export-res-xlsx",
                    color="success",
                    size="sm",
                    className="fw-bold",
                ),
                dbc.Button(
                    [
                        html.I(className="bi bi-filetype-csv me-1",
                               style={"fontSize": "16px"},
                               **{"aria-hidden": "true"}),
                        " CSV",
                    ],
                    id="btn-export-res-csv",
                    color="primary",
                    size="sm",
                    className="fw-bold",
                ),
                dcc.Download(id="download-res-xlsx"),
                dcc.Download(id="download-res-csv"),
            ]),
        ])),
        dbc.CardBody([
            dbc.Row([
                dbc.Col([
                    dbc.Input(
                        id="search-reservations",
                        placeholder="Rechercher par client, chambre, CIN...",
                        type="text",
                        debounce=True,
                        style={"height": "var(--input-height)"},
                    ),
                ], md=6),
            ], className="mb-3"),
            html.Div(id="reservations-table", children=[]),
        ]),
    ], className="mb-4")


def section_occupations_table():
    """Table des occupations en cours avec recherche."""
    return dbc.Card([
        dbc.CardHeader(html.H5([
            bi("bed", size=18, style={"marginRight": "8px"}),
            "Occupations en cours",
        ])),
        dbc.CardBody([
            dbc.Row([
                dbc.Col([
                    dbc.Input(
                        id="search-occupations",
                        placeholder="Rechercher par client, chambre, CIN...",
                        type="text",
                        debounce=True,
                        style={"height": "var(--input-height)"},
                    ),
                ], md=6),
            ], className="mb-3"),
            html.Div(id="occupations-table", children=[]),
        ]),
    ], className="mb-4")


# ===================== MODAL D'AIDE =====================

def help_modal():
    """Modal d'aide contextuelle."""
    return dbc.Modal([
        dbc.ModalHeader(dbc.ModalTitle([
            bi("question-circle", size=20, style={"marginRight": "8px"}),
            html.Span(id="help-modal-title", children="Aide"),
        ])),
        dbc.ModalBody(id="help-modal-body", children=""),
        dbc.ModalFooter([
            dbc.Button("Fermer", id="btn-close-help", color="secondary"),
        ]),
    ], id="help-modal", is_open=False, centered=True, size="lg")


# ===================== TOAST NOTIFICATIONS =====================

def action_toast():
    """Toast de notification pour les actions."""
    return dbc.Toast(
        id="action-toast",
        is_open=False,
        dismissable=True,
        duration=4000,
        style={"position": "fixed", "top": 20, "right": 20, "width": 400, "zIndex": 9999},
    )


# ===================== LAYOUT PRINCIPAL =====================

def layout(**kwargs):
    """Page Réception : 6 onglets + section commune.
    **kwargs est requis car Dash appelle layout() avec les paramètres URL."""
    return html.Div([
        # Composant Location pour lire les paramètres URL (navigation depuis le dashboard)
        dcc.Location(id="actions-url", refresh=False),
        # Store pour les données de pré-remplissage depuis l'URL
        dcc.Store(id="actions-prefill", data={}),

        # En-tête de page
        dbc.Row([
            dbc.Col([
                html.H3([
                    bi("desk", size=28, style={"marginRight": "10px"}),
                    "Réception",
                ], className="mb-3"),
            ], md=9),
        ]),

        # Onglets principaux — nav-pills style
        dbc.Tabs(
            id="tabs-reception",
            active_tab="tab-reservation",
            children=[
                tab_reservation(),
                tab_checkin(),
                tab_liberer(),
                tab_annuler(),
                tab_maintenance(),
                tab_nettoyage(),
            ],
            className="nav-pills mb-4",
        ),

        # Séparateur
        html.Hr(className="mb-4"),

        # Section commune : Arrivées / Départs
        section_arrivees_departs(),

        # Section commune : Table des réservations actives
        section_reservations_table(),

        # Section commune : Table des occupations en cours
        section_occupations_table(),

        # Toast de notification
        action_toast(),

        # Modal d'aide
        help_modal(),

        # Intervalle de rafraîchissement automatique (toutes les 60 secondes)
        dcc.Interval(id="interval-refresh", interval=60000, n_intervals=0),
    ])


# ===================== CALLBACKS =====================

# ---------- 0. Navigation depuis le dashboard (URL params) ----------

from urllib.parse import parse_qs

@dash.callback(
    Output("tabs-reception", "active_tab", allow_duplicate=True),
    Output("actions-prefill", "data"),
    Input("actions-url", "search"),
    prevent_initial_call='initial_duplicate',
)
def handle_url_navigation(search):
    """Lit les paramètres URL pour naviguer vers le bon onglet et
    pré-remplir le champ chambre quand on vient du dashboard.
    URLs supportées :
      /actions?tab=tab-reservation&chambre=5
      /actions?tab=tab-checkin&chambre=3
    """
    try:
        prefill = {}
        target_tab = dash.no_update

        if search:
            params = parse_qs(search.lstrip("?"))
            tab = params.get("tab", [None])[0]
            chambre = params.get("chambre", [None])[0]

            if chambre:
                try:
                    prefill["chambre_id"] = int(chambre)
                except (ValueError, TypeError):
                    pass

            valid_tabs = {
                "tab-reservation", "tab-checkin", "tab-liberer",
                "tab-annuler", "tab-maintenance", "tab-nettoyage",
            }
            if tab in valid_tabs:
                target_tab = tab

        return target_tab, prefill
    except Exception as e:
        logger.error("Erreur handle_url_navigation : %s", e)
        return dash.no_update, {}


# ---------- 1. update_res_chambres ----------
@dash.callback(
    Output("res-chambre", "options"),
    Output("res-chambre", "value"),
    Input("tabs-reception", "active_tab"),
    Input("action-toast", "is_open"),
    State("actions-prefill", "data"),
)
def update_res_chambres(active_tab, toast_closed, prefill):
    """Remplit le dropdown des chambres pour la réservation.
    Inclut toutes les chambres avec leur état et prix.
    Pré-remplit la chambre si navigation depuis le dashboard."""
    try:
        chambres = db.get_all_chambres()
        options = []
        for c in chambres:
            label = f"Ch. {c['numero']} - {c['type']} - {formater_montant(c['prix'])}/nuit ({ETAT_LABELS.get(c['etat'], c['etat'])})"
            options.append({"label": label, "value": c["id"]})
        # Pré-remplir la chambre si fournie dans l'URL
        chambre_value = None
        if prefill and prefill.get("chambre_id"):
            chambre_value = prefill["chambre_id"]
        return options, chambre_value
    except Exception as e:
        logger.error("Erreur update_res_chambres : %s", e)
        return [], None


# ---------- 2. update_montant_estime ----------
@dash.callback(
    Output("res-montant-estime", "children"),
    Output("res-montant", "value"),
    Output("res-montant-warning", "children"),
    Input("res-chambre", "value"),
    Input("res-date-entree", "date"),
    Input("res-date-sortie", "date"),
    State("res-montant", "value"),
)
def update_montant_estime(chambre_id, date_entree, date_sortie, montant_manuel):
    """Calcule automatiquement le montant estimé = prix × nombre de nuits.
    Avertit si le montant manuel diffère de >10% du calculé (Correction Défaut 4)."""
    try:
        if not chambre_id or not date_entree or not date_sortie:
            return "Sélectionnez une chambre et des dates", None, None

        chambre = db.get_chambre_by_id(chambre_id)
        if not chambre:
            return "Chambre introuvable", None, None

        d_entree = datetime.strptime(date_entree, "%Y-%m-%d")
        d_sortie = datetime.strptime(date_sortie, "%Y-%m-%d")
        nb_nuits = (d_sortie - d_entree).days

        if nb_nuits <= 0:
            return "Dates invalides", None, None

        montant_calcule = chambre["prix"] * nb_nuits
        montant_formate = formater_montant(montant_calcule)

        # Warning si montant manuel diffère de >10% (Correction Défaut 4)
        warning = None
        if montant_manuel is not None and montant_manuel > 0:
            ecart = abs(float(montant_manuel) - montant_calcule) / montant_calcule * 100
            if ecart > 10:
                warning = dbc.Alert(
                    [
                        bi("exclamation-triangle", size=14, style={"marginRight": "5px"}),
                        f"Le montant saisi ({formater_montant(montant_manuel)}) diffère de plus de 10% "
                        f"du montant estimé ({montant_formate}). Vérifiez le montant.",
                    ],
                    color="warning",
                    style={"padding": "5px 10px", "fontSize": "0.85em"},
                )

        return f"{montant_formate} ({nb_nuits} nuit(s))", montant_calcule, warning
    except Exception as e:
        logger.error("Erreur update_montant_estime : %s", e)
        return "Erreur de calcul", None, None


# ---------- 3. update_chevauchement_alert ----------
@dash.callback(
    Output("res-chevauchement-alert", "children"),
    Input("res-chambre", "value"),
    Input("res-date-entree", "date"),
    Input("res-date-sortie", "date"),
)
def update_chevauchement_alert(chambre_id, date_entree, date_sortie):
    """Détection en temps réel des chevauchements de réservation."""
    try:
        if not chambre_id or not date_entree or not date_sortie:
            return None

        chevauchement, msg = db.verifier_chevauchement(chambre_id, date_entree, date_sortie)
        if chevauchement:
            return dbc.Alert(
                [
                    bi("exclamation-triangle", size=16, style={"marginRight": "5px"}),
                    msg,
                ],
                color="danger",
                style={"padding": "8px 12px"},
            )
        return dbc.Alert(
            [
                bi("check-circle", size=16, style={"marginRight": "5px"}),
                "Aucun chevauchement détecté.",
            ],
            color="success",
            style={"padding": "8px 12px"},
        )
    except Exception as e:
        logger.error("Erreur update_chevauchement_alert : %s", e)
        return None


# ---------- 4. creer_reservation ----------
@dash.callback(
    Output("action-toast", "children", allow_duplicate=True),
    Output("action-toast", "is_open", allow_duplicate=True),
    Output("action-toast", "icon", allow_duplicate=True),
    Output("global-refresh", "data", allow_duplicate=True),
    Input("btn-creer-reservation", "n_clicks"),
    State("res-chambre", "value"),
    State("res-client", "value"),
    State("res-cin", "value"),
    State("res-date-entree", "date"),
    State("res-date-sortie", "date"),
    State("res-montant", "value"),
    State("res-paiement", "value"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def creer_reservation(n_clicks, chambre_id, client_nom, client_cin, date_entree, date_sortie, montant, paiement, auth_state):
    """Crée une nouvelle réservation après validation."""
    try:
        if not n_clicks:
            return dash.no_update, dash.no_update, dash.no_update, dash.no_update

        # Vérification authentification
        utilisateur = verifier_auth(auth_state)
        if not utilisateur:
            return "Erreur : vous devez être connecté.", True, "danger", dash.no_update

        # Validations
        erreurs = []
        if not chambre_id:
            erreurs.append("Chambre obligatoire.")
        if not client_nom or not client_nom.strip():
            erreurs.append("Nom du client obligatoire.")
        if not date_entree:
            erreurs.append("Date d'entrée obligatoire.")
        if not date_sortie:
            erreurs.append("Date de sortie obligatoire.")
        if date_entree and date_sortie and date_entree >= date_sortie:
            erreurs.append("La date d'entrée doit être antérieure à la date de sortie.")

        if erreurs:
            return "Erreurs : " + " | ".join(erreurs), True, "danger", dash.no_update

        montant_val = float(montant) if montant else 0.0
        paiement_val = "confirmed" in (paiement or [])
        cin_val = client_cin or ""

        # Ajouter l'heure aux dates pour tracabilité
        date_entree_full = date_entree + " " + datetime.now().strftime("%H:%M:%S") if date_entree and len(date_entree) == 10 else date_entree
        date_sortie_full = date_sortie + " 23:59:59" if date_sortie and len(date_sortie) == 10 else date_sortie

        ok, msg = db.creer_reservation(
            chambre_id, client_nom.strip(), cin_val,
            date_entree_full, date_sortie_full, montant_val, paiement_val,
        )

        # Journalisation
        if ok:
            db.enregistrer_action(utilisateur, "reservation", msg)
            return msg, True, "success", datetime.now().isoformat()

        return msg, True, "danger", dash.no_update
    except Exception as e:
        logger.error("Erreur creer_reservation : %s", e)
        return f"Erreur inattendue : {e}", True, "danger", dash.no_update


# ---------- 5. update_checkin_chambres ----------
@dash.callback(
    Output("cin-chambre", "options"),
    Output("cin-chambre", "value"),
    Input("tabs-reception", "active_tab"),
    Input("action-toast", "is_open"),
    State("actions-prefill", "data"),
)
def update_checkin_chambres(active_tab, toast_closed, prefill):
    """Remplit le dropdown des chambres pour le check-in (libres ou réservées uniquement).
    Pré-remplit la chambre si navigation depuis le dashboard."""
    try:
        chambres = db.get_all_chambres()
        options = []
        for c in chambres:
            if c["etat"] in ("libre", "reservee"):
                label = f"Ch. {c['numero']} - {c['type']} - {formater_montant(c['prix'])}/nuit ({ETAT_LABELS.get(c['etat'], c['etat'])})"
                options.append({"label": label, "value": c["id"]})
        # Pré-remplir la chambre si fournie dans l'URL
        chambre_value = None
        if prefill and prefill.get("chambre_id"):
            chambre_value = prefill["chambre_id"]
        return options, chambre_value
    except Exception as e:
        logger.error("Erreur update_checkin_chambres : %s", e)
        return [], None


# ---------- 6. update_date_sortie_estimee ----------
@dash.callback(
    Output("cin-date-sortie-estimee", "value"),
    Output("cin-montant", "value"),
    Input("cin-chambre", "value"),
    Input("cin-date-entree", "date"),
    Input("cin-nuits", "value"),
)
def update_date_sortie_estimee(chambre_id, date_entree, nb_nuits):
    """Calcule la date de sortie estimée et le montant pour le check-in direct."""
    try:
        if not date_entree or not nb_nuits or int(nb_nuits) < 1:
            return "", None

        d_entree = datetime.strptime(date_entree, "%Y-%m-%d")
        d_sortie = d_entree + timedelta(days=int(nb_nuits))
        date_sortie_str = d_sortie.strftime("%d/%m/%Y")

        # Calcul du montant
        montant = None
        if chambre_id:
            chambre = db.get_chambre_by_id(chambre_id)
            if chambre:
                montant = chambre["prix"] * int(nb_nuits)

        return date_sortie_str, montant
    except Exception as e:
        logger.error("Erreur update_date_sortie_estimee : %s", e)
        return "", None


# ---------- 7. checkin_direct ----------
@dash.callback(
    Output("action-toast", "children", allow_duplicate=True),
    Output("action-toast", "is_open", allow_duplicate=True),
    Output("action-toast", "icon", allow_duplicate=True),
    Output("cin-cin-feedback", "children"),
    Output("global-refresh", "data", allow_duplicate=True),
    Input("btn-checkin-direct", "n_clicks"),
    State("cin-chambre", "value"),
    State("cin-client", "value"),
    State("cin-cin", "value"),
    State("cin-date-entree", "date"),
    State("cin-nuits", "value"),
    State("cin-montant", "value"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def checkin_direct(n_clicks, chambre_id, client_nom, client_cin, date_entree, nb_nuits, montant, auth_state):
    """Effectue un check-in direct pour un client sans réservation.
    Validation CIN : longueur >=5, alphanumérique uniquement (Correction Défaut 8)."""
    try:
        if not n_clicks:
            return dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update

        # Vérification authentification
        utilisateur = verifier_auth(auth_state)
        if not utilisateur:
            return "Erreur : vous devez être connecté.", True, "danger", dash.no_update, dash.no_update

        # Validation CIN (Correction Défaut 8)
        cin_feedback = None
        if client_cin:
            if len(client_cin) < 5:
                cin_feedback = html.Span(
                    [
                        bi("exclamation-triangle", size=12, style={"marginRight": "4px"}),
                        "Le CIN doit contenir au moins 5 caractères.",
                    ],
                    style={"color": "#e74c3c"},
                )
            elif not client_cin.isalnum():
                cin_feedback = html.Span(
                    [
                        bi("exclamation-triangle", size=12, style={"marginRight": "4px"}),
                        "Le CIN doit contenir uniquement des caractères alphanumériques.",
                    ],
                    style={"color": "#e74c3c"},
                )

        if client_cin and (len(client_cin) < 5 or not client_cin.isalnum()):
            return "CIN invalide : minimum 5 caractères alphanumériques.", True, "danger", cin_feedback, dash.no_update

        # Validations générales
        erreurs = []
        if not chambre_id:
            erreurs.append("Chambre obligatoire.")
        if not client_nom or not client_nom.strip():
            erreurs.append("Nom du client obligatoire.")
        if not client_cin or not client_cin.strip():
            erreurs.append("CIN obligatoire pour le check-in direct.")
        if not date_entree:
            erreurs.append("Date d'entrée obligatoire.")
        if not nb_nuits or int(nb_nuits) < 1:
            erreurs.append("Durée (nuits) obligatoire et >= 1.")

        if erreurs:
            return "Erreurs : " + " | ".join(erreurs), True, "danger", cin_feedback, dash.no_update

        montant_val = float(montant) if montant else 0.0

        # Ajouter l'heure à la date d'entrée pour traçabilité et calculer la sortie prévue
        date_entree_full = date_entree + " " + datetime.now().strftime("%H:%M:%S") if date_entree and len(date_entree) == 10 else date_entree
        date_sortie_prevue = (
            datetime.strptime(date_entree[:10], "%Y-%m-%d") + timedelta(days=int(nb_nuits))
        ).strftime("%Y-%m-%d") if date_entree and nb_nuits else None

        ok, msg = db.creer_occupation(
            chambre_id, client_nom.strip(), client_cin.strip(),
            date_entree_full, montant_val, utilisateur,
            date_sortie=date_sortie_prevue,
        )

        if ok:
            return msg, True, "success", cin_feedback, datetime.now().isoformat()
        return msg, True, "danger", cin_feedback, dash.no_update
    except Exception as e:
        logger.error("Erreur checkin_direct : %s", e)
        return f"Erreur inattendue : {e}", True, "danger", dash.no_update, dash.no_update


# ---------- 8. liberer_chambre ----------
@dash.callback(
    Output("liberer-chambre", "options"),
    Output("liberer-chambre", "value"),
    Output("liberer-info", "children"),
    Input("tabs-reception", "active_tab"),
    Input("action-toast", "is_open"),
    State("liberer-chambre", "value"),
)
def update_liberer_dropdown(active_tab, toast_closed, current_value):
    """Remplit le dropdown des chambres occupées."""
    try:
        chambres = db.get_chambres_by_etat("occupee")
        options = []
        for c in chambres:
            # Trouver l'occupation en cours pour cette chambre
            occupations = db.get_occupations_en_cours()
            client_info = ""
            for occ in occupations:
                if occ["chambre_id"] == c["id"]:
                    client_info = f" - {occ['client_nom']}"
                    break
            label = f"Ch. {c['numero']} ({c['type']}){client_info}"
            options.append({"label": label, "value": c["id"]})

        # Info sur la chambre sélectionnée
        info = None
        if current_value:
            occupations = db.get_occupations_en_cours()
            for occ in occupations:
                if occ["chambre_id"] == current_value:
                    info = html.Small(f"Client : {occ['client_nom']} | Depuis : {format_date_fr(occ['date_entree'])}",
                                     className="text-muted")
                    break

        return options, current_value if current_value in [o["value"] for o in options] else None, info
    except Exception as e:
        logger.error("Erreur update_liberer_dropdown : %s", e)
        return [], None, None


@dash.callback(
    Output("modal-liberer-confirm", "is_open"),
    Output("modal-liberer-body", "children"),
    Output("global-refresh", "data", allow_duplicate=True),
    Input("btn-liberer", "n_clicks"),
    Input("btn-modal-liberer-confirm", "n_clicks"),
    Input("btn-modal-liberer-cancel", "n_clicks"),
    State("liberer-chambre", "value"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def liberer_chambre(btn_click, btn_confirm, btn_cancel, chambre_id, auth_state):
    """Libère une chambre occupée avec confirmation modale."""
    try:
        ctx = callback_context
        if not ctx.triggered:
            return False, "", dash.no_update

        trigger_id = ctx.triggered[0]["prop_id"].split(".")[0]

        if trigger_id == "btn-liberer":
            # Ouvrir le modal de confirmation
            if not chambre_id:
                return False, "", dash.no_update
            chambre = db.get_chambre_by_id(chambre_id)
            occupations = db.get_occupations_en_cours()
            client_nom = ""
            for occ in occupations:
                if occ["chambre_id"] == chambre_id:
                    client_nom = occ["client_nom"]
                    break
            body = html.Div([
                html.P(f"Voulez-vous vraiment libérer la chambre {chambre['numero']} ?"),
                html.P(f"Client actuel : {client_nom}", className="fw-bold"),
                html.P([
                    bi("exclamation-triangle", size=14, style={"marginRight": "4px"}),
                    "Cette action est irréversible.",
                ], className="text-danger"),
            ])
            return True, body, dash.no_update

        elif trigger_id == "btn-modal-liberer-cancel":
            return False, "", dash.no_update

        elif trigger_id == "btn-modal-liberer-confirm":
            # Vérification authentification
            utilisateur = verifier_auth(auth_state)
            if not utilisateur:
                return False, "Erreur : vous devez être connecté.", dash.no_update

            if not chambre_id:
                return False, "", dash.no_update

            ok, msg = db.liberer_chambre(chambre_id, utilisateur)
            return False, "", datetime.now().isoformat()

        return False, "", dash.no_update
    except Exception as e:
        logger.error("Erreur liberer_chambre : %s", e)
        return False, "", dash.no_update


# ---------- 9. annuler_reservation ----------
@dash.callback(
    Output("annuler-reservation", "options"),
    Output("annuler-reservation", "value"),
    Output("annuler-info", "children"),
    Input("tabs-reception", "active_tab"),
    Input("action-toast", "is_open"),
    State("annuler-reservation", "value"),
)
def update_annuler_dropdown(active_tab, toast_closed, current_value):
    """Remplit le dropdown des réservations actives."""
    try:
        reservations = db.get_reservations_actives()
        options = []
        for r in reservations:
            label = f"Rés. #{r['id']} - Ch.{r['numero']} - {r['client_nom']} ({format_date_fr(r['date_entree'])} → {format_date_fr(r['date_sortie'])})"
            options.append({"label": label, "value": r["id"]})

        # Info sur la réservation sélectionnée
        info = None
        if current_value:
            for r in reservations:
                if r["id"] == current_value:
                    info = html.Small(
                        f"Chambre : {r['numero']} | Client : {r['client_nom']} | "
                        f"Du {format_date_fr(r['date_entree'])} au {format_date_fr(r['date_sortie'])} | "
                        f"Montant : {formater_montant(r['montant'])}",
                        className="text-muted",
                    )
                    break

        valid_values = [o["value"] for o in options]
        return options, current_value if current_value in valid_values else None, info
    except Exception as e:
        logger.error("Erreur update_annuler_dropdown : %s", e)
        return [], None, None


@dash.callback(
    Output("modal-annuler-confirm", "is_open"),
    Output("modal-annuler-body", "children"),
    Output("global-refresh", "data", allow_duplicate=True),
    Input("btn-annuler", "n_clicks"),
    Input("btn-modal-annuler-confirm", "n_clicks"),
    Input("btn-modal-annuler-cancel", "n_clicks"),
    State("annuler-reservation", "value"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def annuler_reservation(btn_click, btn_confirm, btn_cancel, reservation_id, auth_state):
    """Annule une réservation active avec confirmation modale."""
    try:
        ctx = callback_context
        if not ctx.triggered:
            return False, "", dash.no_update

        trigger_id = ctx.triggered[0]["prop_id"].split(".")[0]

        if trigger_id == "btn-annuler":
            # Ouvrir le modal de confirmation
            if not reservation_id:
                return False, "", dash.no_update
            reservations = db.get_reservations_actives()
            res = None
            for r in reservations:
                if r["id"] == reservation_id:
                    res = r
                    break
            if not res:
                return False, "", dash.no_update

            body = html.Div([
                html.P(f"Voulez-vous vraiment annuler la réservation #{res['id']} ?"),
                html.P(f"Client : {res['client_nom']} | Chambre : {res['numero']}", className="fw-bold"),
                html.P(f"Période : {format_date_fr(res['date_entree'])} → {format_date_fr(res['date_sortie'])}", className="fw-bold"),
                html.P([
                    bi("exclamation-triangle", size=14, style={"marginRight": "4px"}),
                    "Cette action est irréversible.",
                ], className="text-danger"),
            ])
            return True, body, dash.no_update

        elif trigger_id == "btn-modal-annuler-cancel":
            return False, "", dash.no_update

        elif trigger_id == "btn-modal-annuler-confirm":
            # Vérification authentification
            utilisateur = verifier_auth(auth_state)
            if not utilisateur:
                return False, "Erreur : vous devez être connecté.", dash.no_update

            if not reservation_id:
                return False, "", dash.no_update

            ok, msg = db.annuler_reservation(reservation_id, utilisateur)
            return False, "", datetime.now().isoformat()

        return False, "", dash.no_update
    except Exception as e:
        logger.error("Erreur annuler_reservation : %s", e)
        return False, "", dash.no_update


# ---------- 10. mettre_maintenance ----------
@dash.callback(
    Output("action-toast", "children", allow_duplicate=True),
    Output("action-toast", "is_open", allow_duplicate=True),
    Output("action-toast", "icon", allow_duplicate=True),
    Output("maint-chambre", "options"),
    Output("maint-chambre", "value"),
    Output("maint-liste", "children"),
    Output("global-refresh", "data", allow_duplicate=True),
    Input("btn-maintenance", "n_clicks"),
    Input("btn-retour-libre-maint", "n_clicks"),
    State("maint-chambre", "value"),
    State("maint-commentaire", "value"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def mettre_maintenance(btn_maint, btn_retour, chambre_id, commentaire, auth_state):
    """Met une chambre en maintenance ou la remet en libre.
    Vérifie les réservations actives avant (Correction Défaut 5)."""
    try:
        ctx = callback_context
        if not ctx.triggered:
            return dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update

        trigger_id = ctx.triggered[0]["prop_id"].split(".")[0]

        # Vérification authentification
        utilisateur = verifier_auth(auth_state)
        if not utilisateur:
            return "Erreur : vous devez être connecté.", True, "danger", dash.no_update, dash.no_update, dash.no_update, dash.no_update

        if trigger_id == "btn-maintenance":
            if not chambre_id:
                return "Veuillez sélectionner une chambre.", True, "warning", dash.no_update, dash.no_update, dash.no_update, dash.no_update

            commentaire_val = (commentaire or "")[:200]
            ok, msg = db.mettre_en_maintenance(chambre_id, commentaire_val, utilisateur)

            # Rafraîchir la liste et le dropdown
            chambres_maint = db.get_chambres_by_etat("maintenance")
            liste = _render_etat_list(chambres_maint, "maintenance")

            # Mettre à jour le dropdown (exclure occupées)
            all_chambres = db.get_all_chambres()
            options = []
            for c in all_chambres:
                if c["etat"] != "occupee":
                    label = f"Ch. {c['numero']} - {c['type']} ({ETAT_LABELS.get(c['etat'], c['etat'])})"
                    options.append({"label": label, "value": c["id"]})

            return msg, True, "success" if ok else "danger", options, None, liste, datetime.now().isoformat() if ok else dash.no_update

        elif trigger_id == "btn-retour-libre-maint":
            if not chambre_id:
                return "Veuillez sélectionner une chambre.", True, "warning", dash.no_update, dash.no_update, dash.no_update, dash.no_update

            ok, msg = db.remettre_libre(chambre_id, utilisateur)

            # Rafraîchir
            chambres_maint = db.get_chambres_by_etat("maintenance")
            liste = _render_etat_list(chambres_maint, "maintenance")

            all_chambres = db.get_all_chambres()
            options = []
            for c in all_chambres:
                if c["etat"] != "occupee":
                    label = f"Ch. {c['numero']} - {c['type']} ({ETAT_LABELS.get(c['etat'], c['etat'])})"
                    options.append({"label": label, "value": c["id"]})

            return msg, True, "success" if ok else "danger", options, None, liste, datetime.now().isoformat() if ok else dash.no_update

        return dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update
    except Exception as e:
        logger.error("Erreur mettre_maintenance : %s", e)
        return f"Erreur inattendue : {e}", True, "danger", dash.no_update, dash.no_update, dash.no_update, dash.no_update


# ---------- 11. mettre_nettoyage ----------
@dash.callback(
    Output("action-toast", "children", allow_duplicate=True),
    Output("action-toast", "is_open", allow_duplicate=True),
    Output("action-toast", "icon", allow_duplicate=True),
    Output("net-chambre", "options"),
    Output("net-chambre", "value"),
    Output("net-liste", "children"),
    Output("global-refresh", "data", allow_duplicate=True),
    Input("btn-nettoyage", "n_clicks"),
    Input("btn-retour-libre-net", "n_clicks"),
    State("net-chambre", "value"),
    State("net-commentaire", "value"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def mettre_nettoyage(btn_net, btn_retour, chambre_id, commentaire, auth_state):
    """Met une chambre en nettoyage ou la remet en libre."""
    try:
        ctx = callback_context
        if not ctx.triggered:
            return dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update

        trigger_id = ctx.triggered[0]["prop_id"].split(".")[0]

        # Vérification authentification
        utilisateur = verifier_auth(auth_state)
        if not utilisateur:
            return "Erreur : vous devez être connecté.", True, "danger", dash.no_update, dash.no_update, dash.no_update, dash.no_update

        if trigger_id == "btn-nettoyage":
            if not chambre_id:
                return "Veuillez sélectionner une chambre.", True, "warning", dash.no_update, dash.no_update, dash.no_update, dash.no_update

            commentaire_val = (commentaire or "")[:200]
            ok, msg = db.mettre_en_nettoyage(chambre_id, commentaire_val, utilisateur)

            # Rafraîchir la liste et le dropdown
            chambres_net = db.get_chambres_by_etat("nettoyage")
            liste = _render_etat_list(chambres_net, "nettoyage")

            all_chambres = db.get_all_chambres()
            options = []
            for c in all_chambres:
                if c["etat"] != "occupee":
                    label = f"Ch. {c['numero']} - {c['type']} ({ETAT_LABELS.get(c['etat'], c['etat'])})"
                    options.append({"label": label, "value": c["id"]})

            return msg, True, "success" if ok else "danger", options, None, liste, datetime.now().isoformat() if ok else dash.no_update

        elif trigger_id == "btn-retour-libre-net":
            if not chambre_id:
                return "Veuillez sélectionner une chambre.", True, "warning", dash.no_update, dash.no_update, dash.no_update, dash.no_update

            ok, msg = db.remettre_libre(chambre_id, utilisateur)

            # Rafraîchir
            chambres_net = db.get_chambres_by_etat("nettoyage")
            liste = _render_etat_list(chambres_net, "nettoyage")

            all_chambres = db.get_all_chambres()
            options = []
            for c in all_chambres:
                if c["etat"] != "occupee":
                    label = f"Ch. {c['numero']} - {c['type']} ({ETAT_LABELS.get(c['etat'], c['etat'])})"
                    options.append({"label": label, "value": c["id"]})

            return msg, True, "success" if ok else "danger", options, None, liste, datetime.now().isoformat() if ok else dash.no_update

        return dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update
    except Exception as e:
        logger.error("Erreur mettre_nettoyage : %s", e)
        return f"Erreur inattendue : {e}", True, "danger", dash.no_update, dash.no_update, dash.no_update, dash.no_update


# ---------- 12. retour_libre ----------
@dash.callback(
    Output("maint-chambre", "options", allow_duplicate=True),
    Output("net-chambre", "options", allow_duplicate=True),
    Input("interval-refresh", "n_intervals"),
    prevent_initial_call=True,
)
def retour_libre_refresh(n_intervals):
    """Rafraîchit les dropdowns maintenance et nettoyage périodiquement."""
    try:
        all_chambres = db.get_all_chambres()
        options = []
        for c in all_chambres:
            if c["etat"] != "occupee":
                label = f"Ch. {c['numero']} - {c['type']} ({ETAT_LABELS.get(c['etat'], c['etat'])})"
                options.append({"label": label, "value": c["id"]})
        return options, options
    except Exception as e:
        logger.error("Erreur retour_libre_refresh : %s", e)
        return dash.no_update, dash.no_update


# ---------- 13. update_arrivees_departs ----------
@dash.callback(
    Output("arrivees-card", "children"),
    Output("departs-card", "children"),
    Input("interval-refresh", "n_intervals"),
    Input("action-toast", "is_open"),
)
def update_arrivees_departs(n_intervals, toast_closed):
    """Met à jour les cartes des arrivées et départs du jour."""
    try:
        # Arrivées du jour
        arrivees = db.get_arrivees_today()
        if not arrivees:
            arrivees_content = empty_state(
                "box-arrow-in-right",
                "Aucune arrivée prévue",
                "Aujourd'hui",
            )
        else:
            arrivees_content = html.Ul([
                html.Li([
                    html.Strong(f"Ch. {a['numero']}"),
                    f" - {a['client_nom']}",
                    html.Br(),
                    html.Small(f"Du {format_date_fr(a['date_entree'])} au {format_date_fr(a['date_sortie'])} | {formater_montant(a['montant'])}",
                               className="text-muted"),
                ], className="mb-2")
                for a in arrivees
            ], className="list-unstyled mb-0")

        # Départs du jour
        departs = db.get_departs_today()
        if not departs:
            departs_content = empty_state(
                "box-arrow-right",
                "Aucun départ prévu",
                "Aujourd'hui",
            )
        else:
            departs_content = html.Ul([
                html.Li([
                    html.Strong(f"Ch. {d['numero']}"),
                    f" - {d.get('client_nom', 'N/A')}",
                    html.Br(),
                    html.Small(
                        f"Source : {d.get('source', 'N/A')} | "
                        f"Montant : {formater_montant(d.get('montant', 0))}",
                        className="text-muted",
                    ),
                ], className="mb-2")
                for d in departs
            ], className="list-unstyled mb-0")

        return arrivees_content, departs_content
    except Exception as e:
        logger.error("Erreur update_arrivees_departs : %s", e)
        return html.P("Erreur de chargement", className="text-danger"), \
               html.P("Erreur de chargement", className="text-danger")


# ---------- 14. update_reservations_table ----------
@dash.callback(
    Output("reservations-table", "children"),
    Input("interval-refresh", "n_intervals"),
    Input("search-reservations", "value"),
    Input("action-toast", "is_open"),
)
def update_reservations_table(n_intervals, search_term, toast_closed):
    """Met à jour la table des réservations actives avec recherche et check-in rapide."""
    try:
        reservations = db.get_reservations_actives()

        # Filtrage par recherche
        if search_term and search_term.strip():
            search_lower = search_term.strip().lower()
            reservations = [
                r for r in reservations
                if search_lower in (r.get("client_nom") or "").lower()
                or search_lower in (r.get("client_cin") or "").lower()
                or search_lower in (r.get("numero") or "").lower()
                or search_lower in str(r.get("id", ""))
            ]

        if not reservations:
            return empty_state(
                "calendar2-check",
                "Aucune réservation active",
                "Les nouvelles réservations apparaîtront ici.",
            )

        # Construction de la table
        header = html.Thead(html.Tr([
            html.Th("ID"),
            html.Th("Chambre"),
            html.Th("Client"),
            html.Th("CIN"),
            html.Th("Entrée"),
            html.Th("Sortie"),
            html.Th("Montant"),
            html.Th("Paiement"),
            html.Th("Action"),
        ]))

        rows = []
        for r in reservations:
            paiement_badge = html.Span(
                [
                    bi("check-lg", size=12, style={"marginRight": "4px"}) if r.get("paiement_confirme")
                    else bi("x-circle", size=12, style={"marginRight": "4px"}),
                    "Confirmé" if r.get("paiement_confirme") else "Non confirmé",
                ],
                className="badge",
                style={
                    "backgroundColor": COULEUR_LIBRE if r.get("paiement_confirme") else COULEUR_OCCUPEE,
                    "color": "white",
                    "padding": "4px 10px",
                    "borderRadius": "10px",
                    "fontSize": "0.8em",
                    "minWidth": "110px",
                    "display": "inline-flex",
                    "alignItems": "center",
                    "justifyContent": "center",
                },
            )

            row = html.Tr([
                html.Td(f"#{r['id']}"),
                html.Td([
                    html.Strong(f"Ch. {r['numero']}"),
                    html.Br(),
                    html.Small(r["type"], className="text-muted"),
                ]),
                html.Td(r["client_nom"]),
                html.Td(r.get("client_cin", ""), className="col-cin"),
                html.Td(format_date_fr(r["date_entree"])),
                html.Td(format_date_fr(r["date_sortie"])),
                html.Td(formater_montant(r.get("montant", 0)), className="col-montant"),
                html.Td(paiement_badge, className="col-paiement"),
                html.Td(
                    dbc.Button(
                        [
                            bi("box-arrow-in-right", size=14),
                        ],
                        id={"type": "btn-quick-checkin", "index": r["id"]},
                        color="success",
                        size="sm",
                        className="btn-icon",
                        n_clicks=0,
                        title="Check-in rapide",
                    ),
                    className="col-action",
                ),
            ])
            rows.append(row)

        table = dbc.Table(
            [header, html.Tbody(rows)],
            bordered=True,
            hover=True,
            responsive=True,
            size="sm",
            className="mt-2",
        )

        count_info = html.Small(f"{len(reservations)} réservation(s) active(s)", className="text-muted")
        return html.Div([count_info, table])
    except Exception as e:
        logger.error("Erreur update_reservations_table : %s", e)
        return html.P("Erreur de chargement de la table.", className="text-danger")


# ---------- 15. update_occupations_table ----------
@dash.callback(
    Output("occupations-table", "children"),
    Input("interval-refresh", "n_intervals"),
    Input("search-occupations", "value"),
    Input("action-toast", "is_open"),
)
def update_occupations_table(n_intervals, search_term, toast_closed):
    """Met à jour la table des occupations en cours avec recherche."""
    try:
        occupations = db.get_occupations_en_cours()

        # Filtrage par recherche
        if search_term and search_term.strip():
            search_lower = search_term.strip().lower()
            occupations = [
                o for o in occupations
                if search_lower in (o.get("client_nom") or "").lower()
                or search_lower in (o.get("client_cin") or "").lower()
                or search_lower in (o.get("numero") or "").lower()
                or search_lower in str(o.get("id", ""))
            ]

        if not occupations:
            return empty_state(
                "bed",
                "Aucune occupation en cours",
                "Les occupations actives apparaîtront ici.",
            )

        # Construction de la table
        header = html.Thead(html.Tr([
            html.Th("ID"),
            html.Th("Chambre"),
            html.Th("Client"),
            html.Th("CIN"),
            html.Th("Entrée"),
            html.Th("Montant"),
            html.Th("Statut"),
        ]))

        rows = []
        for o in occupations:
            statut_badge = html.Span(
                [
                    bi("person", size=12, style={"marginRight": "4px"}),
                    "En cours",
                ],
                style={
                    "backgroundColor": COULEUR_OCCUPEE,
                    "color": "white",
                    "padding": "2px 8px",
                    "borderRadius": "10px",
                    "fontSize": "0.8em",
                },
            )

            row = html.Tr([
                html.Td(f"#{o['id']}"),
                html.Td([
                    html.Strong(f"Ch. {o['numero']}"),
                    html.Br(),
                    html.Small(o["type"], className="text-muted"),
                ]),
                html.Td(o["client_nom"]),
                html.Td(o.get("client_cin", ""), className="col-cin"),
                html.Td(format_date_fr(o["date_entree"])),
                html.Td(formater_montant(o.get("montant", 0)), className="col-montant"),
                html.Td(statut_badge),
            ])
            rows.append(row)

        table = dbc.Table(
            [header, html.Tbody(rows)],
            bordered=True,
            hover=True,
            responsive=True,
            size="sm",
            className="mt-2",
        )

        count_info = html.Small(f"{len(occupations)} occupation(s) en cours", className="text-muted")
        return html.Div([count_info, table])
    except Exception as e:
        logger.error("Erreur update_occupations_table : %s", e)
        return html.P("Erreur de chargement de la table.", className="text-danger")


# ---------- 16. quick_checkin_table ----------
@dash.callback(
    Output("action-toast", "children", allow_duplicate=True),
    Output("action-toast", "is_open", allow_duplicate=True),
    Output("action-toast", "icon", allow_duplicate=True),
    Output("global-refresh", "data", allow_duplicate=True),
    Input({"type": "btn-quick-checkin", "index": ALL}, "n_clicks"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def quick_checkin_table(n_clicks_list, auth_state):
    """Check-in rapide depuis la table des réservations."""
    try:
        ctx = callback_context
        if not ctx.triggered:
            return dash.no_update, dash.no_update, dash.no_update, dash.no_update

        # Trouver quel bouton a été cliqué
        triggered = ctx.triggered[0]
        if not triggered["value"] or triggered["value"] == 0:
            return dash.no_update, dash.no_update, dash.no_update, dash.no_update

        # Extraire l'ID de la réservation depuis le prop_id
        prop_id = triggered["prop_id"]
        # Format : {"type":"btn-quick-checkin","index":N}.n_clicks
        import json
        try:
            prop_dict = json.loads(prop_id.rsplit(".", 1)[0])
            reservation_id = prop_dict["index"]
        except (json.JSONDecodeError, KeyError):
            return "Erreur : impossible d'identifier la réservation.", True, "danger", dash.no_update

        # Vérification authentification
        utilisateur = verifier_auth(auth_state)
        if not utilisateur:
            return "Erreur : vous devez être connecté.", True, "danger", dash.no_update

        ok, msg = db.checkin_from_reservation(reservation_id, utilisateur)

        if ok:
            return msg, True, "success", datetime.now().isoformat()
        return msg, True, "danger", dash.no_update
    except Exception as e:
        logger.error("Erreur quick_checkin_table : %s", e)
        return f"Erreur inattendue : {e}", True, "danger", dash.no_update


# ---------- 17. toggle_help_modal ----------
@dash.callback(
    Output("help-modal", "is_open"),
    Output("help-modal-title", "children"),
    Output("help-modal-body", "children"),
    Input("btn-help-reservation", "n_clicks"),
    Input("btn-help-checkin", "n_clicks"),
    Input("btn-help-liberer", "n_clicks"),
    Input("btn-help-annuler", "n_clicks"),
    Input("btn-help-maintenance", "n_clicks"),
    Input("btn-help-nettoyage", "n_clicks"),
    Input("btn-close-help", "n_clicks"),
    State("help-modal", "is_open"),
    prevent_initial_call=True,
)
def toggle_help_modal(
    help_res, help_checkin, help_liberer, help_annuler, help_maint, help_net, close_help, is_open
):
    """Bascule le modal d'aide contextuelle."""
    try:
        ctx = callback_context
        if not ctx.triggered:
            return dash.no_update, dash.no_update, dash.no_update

        trigger_id = ctx.triggered[0]["prop_id"].split(".")[0]

        # Si on clique sur Fermer, on ferme le modal
        if trigger_id == "btn-close-help":
            return False, dash.no_update, dash.no_update

        # Contenus d'aide pour chaque section
        help_contents = {
            "btn-help-reservation": {
                "title": "Aide - Réservation",
                "body": html.Div([
                    html.P("Créez une nouvelle réservation en remplissant le formulaire :"),
                    html.Ul([
                        html.Li([html.Strong("Chambre : "), "Sélectionnez la chambre souhaitée. Toutes les chambres sont listées."]),
                        html.Li([html.Strong("Client : "), "Nom complet du client (obligatoire)."]),
                        html.Li([html.Strong("CIN : "), "Numéro de carte d'identité nationale du client."]),
                        html.Li([html.Strong("Dates : "), "Sélectionnez la date d'entrée et de sortie."]),
                        html.Li([html.Strong("Montant : "), "Calculé automatiquement (prix × nuits). Modifiable manuellement."]),
                        html.Li([html.Strong("Paiement : "), "Cochez si le paiement est déjà confirmé."]),
                    ]),
                    html.P([
                        bi("exclamation-triangle", size=14, style={"marginRight": "4px"}),
                        "Le système détecte automatiquement les chevauchements de réservation.",
                    ], className="text-warning"),
                    html.P([
                        bi("info-circle", size=14, style={"marginRight": "4px"}),
                        "Un avertissement apparaît si le montant saisi diffère de plus de 10% du montant estimé.",
                    ], className="text-info"),
                ]),
            },
            "btn-help-checkin": {
                "title": "Aide - Check-in Direct",
                "body": html.Div([
                    html.P("Utilisez ce formulaire uniquement pour les clients sans réservation préalable."),
                    html.Ul([
                        html.Li([html.Strong("Chambre : "), "Uniquement les chambres libres ou réservées."]),
                        html.Li([html.Strong("CIN : "), "Obligatoire, minimum 5 caractères alphanumériques."]),
                        html.Li([html.Strong("Durée : "), "Nombre de nuits prévues."]),
                        html.Li([html.Strong("Date de sortie : "), "Calculée automatiquement."]),
                        html.Li([html.Strong("Montant : "), "Calculé automatiquement."]),
                    ]),
                    html.P([
                        bi("info-circle", size=14, style={"marginRight": "4px"}),
                        "Pour les clients avec réservation, utilisez le bouton 'Check-in' dans la table des réservations.",
                    ], className="text-info"),
                ]),
            },
            "btn-help-liberer": {
                "title": "Aide - Libérer Chambre",
                "body": html.Div([
                    html.P("Libérez une chambre occupée lors du départ du client (Check-out)."),
                    html.P("Le montant réel sera recalculé automatiquement en fonction du nombre de nuits réelles."),
                    html.P([
                        bi("exclamation-triangle", size=14, style={"marginRight": "4px"}),
                        "Cette action est irréversible. Une confirmation vous sera demandée.",
                    ], className="text-warning"),
                ]),
            },
            "btn-help-annuler": {
                "title": "Aide - Annuler Réservation",
                "body": html.Div([
                    html.P("Annulez une réservation active."),
                    html.P("La chambre sera remise en libre si c'était la seule réservation active."),
                    html.P([
                        bi("exclamation-triangle", size=14, style={"marginRight": "4px"}),
                        "Cette action est irréversible. Une confirmation vous sera demandée.",
                    ], className="text-warning"),
                ]),
            },
            "btn-help-maintenance": {
                "title": "Aide - Maintenance",
                "body": html.Div([
                    html.P("Mettez une chambre en maintenance pour travaux ou réparations."),
                    html.Ul([
                        html.Li("Impossible de mettre en maintenance une chambre occupée."),
                        html.Li("Le système vérifie les réservations actives avant la mise en maintenance."),
                        html.Li("Utilisez 'Retour à libre' pour remettre la chambre en service."),
                    ]),
                    html.P([
                        bi("exclamation-triangle", size=14, style={"marginRight": "4px"}),
                        "Toute réservation active doit être annulée avant mise en maintenance.",
                    ], className="text-warning"),
                ]),
            },
            "btn-help-nettoyage": {
                "title": "Aide - Nettoyage",
                "body": html.Div([
                    html.P("Mettez une chambre en nettoyage après le départ d'un client."),
                    html.Ul([
                        html.Li("Impossible de mettre en nettoyage une chambre occupée."),
                        html.Li("Utilisez 'Retour à libre' une fois le nettoyage terminé."),
                    ]),
                ]),
            },
        }

        content = help_contents.get(trigger_id)
        if content:
            return not is_open, content["title"], content["body"]

        return dash.no_update, dash.no_update, dash.no_update
    except Exception as e:
        logger.error("Erreur toggle_help_modal : %s", e)
        return False, "Erreur", f"Erreur : {e}"


# ---------- 18. toggle_confirmation_modals ----------
@dash.callback(
    Output("action-toast", "children", allow_duplicate=True),
    Output("action-toast", "is_open", allow_duplicate=True),
    Output("action-toast", "icon", allow_duplicate=True),
    Input("btn-modal-liberer-confirm", "n_clicks"),
    Input("btn-modal-annuler-confirm", "n_clicks"),
    State("liberer-chambre", "value"),
    State("annuler-reservation", "value"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def toggle_confirmation_modals(btn_liberer, btn_annuler, chambre_id, reservation_id, auth_state):
    """Gère les confirmations modales pour les actions irréversibles."""
    try:
        ctx = callback_context
        if not ctx.triggered:
            return dash.no_update, dash.no_update, dash.no_update

        trigger_id = ctx.triggered[0]["prop_id"].split(".")[0]

        # Vérification authentification
        utilisateur = verifier_auth(auth_state)
        if not utilisateur:
            return "Erreur : vous devez être connecté.", True, "danger"

        if trigger_id == "btn-modal-liberer-confirm":
            if chambre_id:
                ok, msg = db.liberer_chambre(chambre_id, utilisateur)
                return msg, True, "success" if ok else "danger"

        elif trigger_id == "btn-modal-annuler-confirm":
            if reservation_id:
                ok, msg = db.annuler_reservation(reservation_id, utilisateur)
                return msg, True, "success" if ok else "danger"

        return dash.no_update, dash.no_update, dash.no_update
    except Exception as e:
        logger.error("Erreur toggle_confirmation_modals : %s", e)
        return f"Erreur inattendue : {e}", True, "danger"


# ===================== FONCTIONS UTILITAIRES POUR RENDU =====================

def _render_etat_list(chambres, etat_type):
    """Rend la liste des chambres dans un état donné (maintenance ou nettoyage)."""
    try:
        if not chambres:
            icon = "tools" if etat_type == "maintenance" else "stars"
            label = "maintenance" if etat_type == "maintenance" else "nettoyage"
            return empty_state(
                icon,
                f"Aucune chambre en {label}",
                f"Les chambres en {label} apparaîtront ici.",
            )

        couleur = ETAT_COULEURS.get(etat_type, "#999999")
        items = []
        for c in chambres:
            commentaire = c.get("etat_commentaire", "") or ""
            date_etat = c.get("etat_date", "") or ""
            items.append(
                dbc.Card([
                    dbc.CardBody([
                        html.Div([
                            html.Strong(f"Chambre {c['numero']}"),
                            badge_etat(c["etat"]),
                        ], style={"display": "flex", "alignItems": "center", "gap": "10px"}),
                        html.Div([
                            html.Small(f"Type : {c['type']}", className="text-muted"),
                            html.Br(),
                            html.Small(f"Depuis : {format_date_fr(date_etat)}", className="text-muted") if date_etat else None,
                            html.Br() if commentaire else None,
                            html.Small(f"Commentaire : {commentaire}", className="text-muted") if commentaire else None,
                        ]),
                    ]),
                ], className="mb-2", outline=True, color=couleur)
            )

        return html.Div(items)
    except Exception as e:
        logger.error("Erreur _render_etat_list : %s", e)
        return html.P("Erreur de chargement.", className="text-danger")


# ===================== INITIALISATION DES DROPDOWNS =====================

@dash.callback(
    Output("maint-chambre", "options", allow_duplicate=True),
    Output("net-chambre", "options", allow_duplicate=True),
    Input("tabs-reception", "active_tab"),
    prevent_initial_call=True,
)
def init_maint_net_dropdowns(active_tab):
    """Initialise les dropdowns maintenance et nettoyage à l'activation de l'onglet."""
    try:
        if active_tab in ("tab-maintenance", "tab-nettoyage"):
            all_chambres = db.get_all_chambres()
            options = []
            for c in all_chambres:
                if c["etat"] != "occupee":
                    label = f"Ch. {c['numero']} - {c['type']} ({ETAT_LABELS.get(c['etat'], c['etat'])})"
                    options.append({"label": label, "value": c["id"]})
            return options, options
        return dash.no_update, dash.no_update
    except Exception as e:
        logger.error("Erreur init_maint_net_dropdowns : %s", e)
        return dash.no_update, dash.no_update


# ===================== INITIALISATION DES LISTES =====================

@dash.callback(
    Output("maint-liste", "children", allow_duplicate=True),
    Output("net-liste", "children", allow_duplicate=True),
    Input("tabs-reception", "active_tab"),
    prevent_initial_call=True,
)
def init_maint_net_lists(active_tab):
    """Initialise les listes de chambres en maintenance et nettoyage."""
    try:
        chambres_maint = db.get_chambres_by_etat("maintenance")
        chambres_net = db.get_chambres_by_etat("nettoyage")
        return _render_etat_list(chambres_maint, "maintenance"), _render_etat_list(chambres_net, "nettoyage")
    except Exception as e:
        logger.error("Erreur init_maint_net_lists : %s", e)
        return dash.no_update, dash.no_update


# ===================== EXPORT RESERVATIONS XLSX =====================

@dash.callback(
    Output("download-res-xlsx", "data"),
    Input("btn-export-res-xlsx", "n_clicks"),
    prevent_initial_call=True,
)
def export_reservations_xlsx(n_clicks):
    """Exporte toutes les réservations (actives, terminées, annulées) au format XLSX
    avec traçabilité complète : statut, paiement, dates."""
    try:
        if not n_clicks:
            return dash.no_update

        reservations = db.get_all_reservations_with_traceability()

        if not reservations:
            return dash.no_update

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Reservations"

        # Styles Excel
        header_font = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
        header_fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        thin_border = Border(
            left=Side(style="thin", color="D5D8DC"),
            right=Side(style="thin", color="D5D8DC"),
            top=Side(style="thin", color="D5D8DC"),
            bottom=Side(style="thin", color="D5D8DC"),
        )
        montant_alignment = Alignment(horizontal="right", vertical="center")
        montant_font = Font(name="Calibri", size=11)
        even_row_fill = PatternFill(start_color="EBF5FB", end_color="EBF5FB", fill_type="solid")

        # Couleurs par statut
        statut_fills = {
            "active": PatternFill(start_color="D4EFDF", end_color="D4EFDF", fill_type="solid"),
            "terminee": PatternFill(start_color="D6DBDF", end_color="D6DBDF", fill_type="solid"),
            "annulee": PatternFill(start_color="FADBD8", end_color="FADBD8", fill_type="solid"),
        }

        # En-têtes de colonnes
        headers = [
            "ID", "Chambre", "Type", "Client", "CIN",
            "Date Entree", "Date Sortie", "Statut",
            "Paiement", "Montant (Ar)", "Date Creation"
        ]
        for col_idx, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = thin_border

        # Données
        statut_labels = {"active": "Active", "terminee": "Terminee", "annulee": "Annulee"}
        for row_idx, r in enumerate(reservations, 2):
            statut_val = r.get("statut", "")
            statut_label = statut_labels.get(statut_val, statut_val)

            paiement = r.get("paiement_confirme")
            if paiement is None or paiement == 0 or paiement is False:
                paiement_text = "Non"
            else:
                paiement_text = "Oui"

            montant = r.get("montant", 0) or 0

            ws.cell(row=row_idx, column=1, value=r.get("id", "")).border = thin_border
            ws.cell(row=row_idx, column=2, value=r.get("numero", "")).border = thin_border
            ws.cell(row=row_idx, column=3, value=r.get("type", "")).border = thin_border
            ws.cell(row=row_idx, column=4, value=r.get("client_nom", "")).border = thin_border
            ws.cell(row=row_idx, column=5, value=r.get("client_cin", "")).border = thin_border
            ws.cell(row=row_idx, column=6, value=format_date_fr(r.get("date_entree", ""))).border = thin_border
            ws.cell(row=row_idx, column=7, value=format_date_fr(r.get("date_sortie", ""))).border = thin_border

            statut_cell = ws.cell(row=row_idx, column=8, value=statut_label)
            statut_cell.border = thin_border
            if statut_val in statut_fills:
                statut_cell.fill = statut_fills[statut_val]

            paiement_cell = ws.cell(row=row_idx, column=9, value=paiement_text)
            paiement_cell.border = thin_border
            if paiement_text == "Oui":
                paiement_cell.fill = PatternFill(start_color="D4EFDF", end_color="D4EFDF", fill_type="solid")
            else:
                paiement_cell.fill = PatternFill(start_color="FADBD8", end_color="FADBD8", fill_type="solid")

            cell_montant = ws.cell(row=row_idx, column=10, value=float(montant))
            cell_montant.number_format = '# ##0" Ar"'
            cell_montant.font = montant_font
            cell_montant.alignment = montant_alignment
            cell_montant.border = thin_border

            ws.cell(row=row_idx, column=11, value=format_date_fr(r.get("date_creation", ""))).border = thin_border

            if row_idx % 2 == 0:
                for col_idx in range(1, 12):
                    if col_idx not in (8, 9):  # Ne pas écraser les couleurs de statut/paiement
                        ws.cell(row=row_idx, column=col_idx).fill = even_row_fill

        # Largeurs de colonnes
        largeurs = [6, 10, 12, 22, 14, 14, 14, 12, 10, 16, 20]
        for col_idx, width in enumerate(largeurs, 1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = width

        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:K{len(reservations) + 1}"

        output = io.BytesIO()
        wb.save(output)
        output.seek(0)

        nom_fichier = f"reservations_traceabilite_{datetime.today().strftime('%Y%m%d_%H%M')}.xlsx"

        return dcc.send_bytes(output.getvalue(), filename=nom_fichier)

    except Exception as e:
        logger.error("Erreur export XLSX réservations : %s", e)
        return dash.no_update


# ===================== EXPORT RESERVATIONS CSV =====================

@dash.callback(
    Output("download-res-csv", "data"),
    Input("btn-export-res-csv", "n_clicks"),
    prevent_initial_call=True,
)
def export_reservations_csv(n_clicks):
    """Exporte toutes les réservations au format CSV avec traçabilité complète."""
    try:
        if not n_clicks:
            return dash.no_update

        reservations = db.get_all_reservations_with_traceability()

        if not reservations:
            return dash.no_update

        output = io.StringIO()
        writer = csv.writer(output, delimiter=';', quoting=csv.QUOTE_MINIMAL)

        # En-têtes CSV
        headers = [
            "ID", "Chambre", "Type", "Client", "CIN",
            "Date Entree", "Date Sortie", "Statut",
            "Paiement", "Montant (Ar)", "Date Creation"
        ]
        writer.writerow(headers)

        statut_labels = {"active": "Active", "terminee": "Terminee", "annulee": "Annulee"}

        # Données
        for r in reservations:
            statut_val = r.get("statut", "")
            statut_label = statut_labels.get(statut_val, statut_val)

            paiement = r.get("paiement_confirme")
            if paiement is None or paiement == 0 or paiement is False:
                paiement_text = "Non"
            else:
                paiement_text = "Oui"

            montant = r.get("montant", 0) or 0
            date_sortie = r.get("date_sortie") or ""

            writer.writerow([
                r.get("id", ""),
                r.get("numero", ""),
                r.get("type", ""),
                r.get("client_nom", ""),
                r.get("client_cin", ""),
                format_date_fr(r.get("date_entree", "")),
                format_date_fr(date_sortie),
                statut_label,
                paiement_text,
                float(montant),
                format_date_fr(r.get("date_creation", "")),
            ])

        csv_content = output.getvalue()
        output.close()

        nom_fichier = f"reservations_traceabilite_{datetime.today().strftime('%Y%m%d_%H%M')}.csv"

        return dcc.send_string(csv_content, filename=nom_fichier, type="text/csv")

    except Exception as e:
        logger.error("Erreur export CSV réservations : %s", e)
        return dash.no_update
