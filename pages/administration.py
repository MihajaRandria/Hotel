"""
pages/administration.py - Page d'administration de l'application hôtelière
Gestion des chambres, modification des prix et zone de danger.
Toutes les opérations critiques incluent vérification d'authentification.
"""

from __future__ import annotations

import dash
from dash import html, dcc, Input, Output, State, callback_context, ALL
import dash_bootstrap_components as dbc
import sys
import os
import logging

# Ajout du répertoire parent au path pour importer les modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import db

logger = logging.getLogger(__name__)

# Enregistrement de la page
dash.register_page(__name__, path="/administration", name="Administration")

# ===================== COULEURS =====================
COLOR_PRIMARY = "#2c3e50"
COLOR_DANGER = "#e74c3c"
COLOR_WARNING = "#f39c12"
COLOR_SUCCESS = "#27ae60"


def _format_prix(v):
    """Formate un montant en Ariary avec séparateur d'espaces."""
    return f"{float(v):,.0f} Ar".replace(",", " ")


# ===================== LAYOUT =====================

def layout(**kwargs):
    """Retourne le layout complet de la page Administration.
    **kwargs est requis car Dash appelle layout() avec les paramètres URL."""

    # ---- Onglet 1 : Gestion des Chambres ----
    tab_gestion_chambres = dbc.Tab(
        label="Gestion des Chambres",
        tab_id="tab-gestion-chambres",
        children=[
            dbc.Card(
                dbc.CardBody([
                    html.H5("Ajouter / Modifier une chambre", className="mb-3",
                            style={"color": COLOR_PRIMARY, "fontWeight": "bold"}),

                    html.Div(className="form-block", children=[
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Numéro", html_for="adm-numero"),
                                dbc.Input(
                                    id="adm-numero",
                                    type="text",
                                    placeholder="Ex : 104",
                                    maxLength=10,
                                ),
                            ], md=3),
                            dbc.Col([
                                dbc.Label("Type", html_for="adm-type"),
                                dbc.Select(
                                    id="adm-type",
                                    options=[
                                        {"label": "Standard", "value": "Standard"},
                                        {"label": "Supérieure", "value": "Supérieure"},
                                        {"label": "Luxe", "value": "Luxe"},
                                        {"label": "Suite", "value": "Suite"},
                                    ],
                                    value="Standard",
                                ),
                            ], md=3),
                            dbc.Col([
                                dbc.Label("Prix (Ar)", html_for="adm-prix"),
                                dbc.Input(
                                    id="adm-prix",
                                    type="number",
                                    placeholder="Ex : 150000",
                                    min=0,
                                ),
                            ], md=3),
                            dbc.Col([
                                dbc.Label(" ", className="d-none d-md-block"),
                                dbc.ButtonGroup([
                                    dbc.Button(
                                        [
                                            html.I(className="bi bi-plus-lg",
                                                   style={"fontSize": "16px", "marginRight": "4px"},
                                                   **{"aria-hidden": "true"}),
                                            "Ajouter",
                                        ],
                                        id="btn-ajouter-chambre",
                                        color="success",
                                        size="sm",
                                        className="me-1",
                                    ),
                                    dbc.Button(
                                        [
                                            html.I(className="bi bi-pencil",
                                                   style={"fontSize": "16px", "marginRight": "4px"},
                                                   **{"aria-hidden": "true"}),
                                            "Modifier",
                                        ],
                                        id="btn-modifier-chambre",
                                        color="warning",
                                        size="sm",
                                        className="me-1",
                                        disabled=True,
                                    ),
                                    dbc.Button(
                                        [
                                            html.I(className="bi bi-trash",
                                                   style={"fontSize": "16px", "marginRight": "4px"},
                                                   **{"aria-hidden": "true"}),
                                            "Supprimer",
                                        ],
                                        id="btn-supprimer-chambre",
                                        color="danger",
                                        size="sm",
                                        disabled=True,
                                    ),
                                ], className="mt-md-2"),
                            ], md=3),
                        ], className="mb-3"),
                    ]),

                    # Champ caché pour stocker l'ID de la chambre sélectionnée
                    html.Div(id="adm-chambre-id", style={"display": "none"}),

                    # Message de retour
                    html.Div(id="adm-message-chambre", className="mb-2"),

                    html.Hr(),

                    html.H5("Liste des chambres", className="mb-3",
                            style={"color": COLOR_PRIMARY, "fontWeight": "bold"}),

                    # Tableau des chambres
                    dbc.Table(
                        id="table-chambres",
                        bordered=True,
                        hover=True,
                        responsive=True,
                        size="sm",
                        style={"cursor": "pointer"},
                        className="mt-2",
                    ),
                ]),
                className="mt-3 shadow-sm",
            )
        ],
    )

    # ---- Onglet 2 : Modifier Prix ----
    tab_modifier_prix = dbc.Tab(
        label="Modifier Prix",
        tab_id="tab-modifier-prix",
        children=[
            dbc.Card(
                dbc.CardBody([
                    html.H5("Modifier le prix d'une chambre", className="mb-3",
                            style={"color": COLOR_PRIMARY, "fontWeight": "bold"}),

                    html.Div(className="form-block", children=[
                        dbc.Row([
                            dbc.Col([
                                dbc.Label("Chambre", html_for="prix-chambre"),
                                dcc.Dropdown(
                                    id="prix-chambre",
                                    placeholder="Sélectionnez une chambre...",
                                    clearable=True,
                                    style={"width": "100%"},
                                ),
                            ], md=5),
                            dbc.Col([
                                dbc.Label("Prix actuel", html_for="prix-actuel-display"),
                                html.Div(
                                    id="prix-actuel-display",
                                    className="form-control-plaintext col-montant",
                                    style={
                                        "fontWeight": "bold",
                                        "color": COLOR_PRIMARY,
                                        "fontSize": "1.1rem",
                                        "paddingTop": "0",
                                    },
                                    children="—",
                                ),
                            ], md=3),
                            dbc.Col([
                                dbc.Label("Nouveau prix (Ar)", html_for="prix-nouveau"),
                                dbc.Input(
                                    id="prix-nouveau",
                                    type="number",
                                    placeholder="Ex : 200000",
                                    min=1,
                                ),
                            ], md=2),
                            dbc.Col([
                                dbc.Label(" ", className="d-none d-md-block"),
                                dbc.Button(
                                    [
                                        html.I(className="bi bi-check-lg",
                                               style={"fontSize": "16px", "marginRight": "4px"},
                                               **{"aria-hidden": "true"}),
                                        "Valider",
                                    ],
                                    id="btn-modifier-prix",
                                    color="primary",
                                    size="sm",
                                    className="mt-md-2",
                                ),
                            ], md=2),
                        ], className="mb-3"),
                    ]),

                    # Message de retour
                    html.Div(id="prix-message", className="mb-2"),
                ]),
                className="mt-3 shadow-sm",
            )
        ],
    )

    # ---- Onglet 3 : Zone de Danger ----
    tab_zone_danger = dbc.Tab(
        label="Zone de Danger",
        tab_id="tab-zone-danger",
        children=[
            dbc.Card(
                dbc.CardBody([
                    # Bannière d'avertissement
                    dbc.Alert(
                        [
                            html.I(className="bi bi-exclamation-triangle",
                                   style={"fontSize": "20px", "marginRight": "8px"},
                                   **{"aria-hidden": "true"}),
                            html.Strong("Attention ! "),
                            "Ces actions sont permanentes et irréversibles",
                        ],
                        color="danger",
                        className="mb-4",
                        style={
                            "fontSize": "1.1rem",
                            "textAlign": "center",
                            "backgroundColor": "#fdedec",
                            "borderColor": COLOR_DANGER,
                            "color": COLOR_DANGER,
                        },
                    ),

                    # Boutons d'action dangereux
                    dbc.Row([
                        dbc.Col([
                            dbc.Card(
                                dbc.CardBody([
                                    html.H6(
                                        [
                                            html.I(className="bi bi-calendar2-x",
                                                   style={"fontSize": "18px", "marginRight": "6px"},
                                                   **{"aria-hidden": "true"}),
                                            "Supprimer les réservations",
                                        ],
                                        className="mb-2",
                                    ),
                                    html.P("Supprime toutes les réservations et libère les chambres réservées.",
                                           className="text-muted small mb-3"),
                                    dbc.Button(
                                        [
                                            html.I(className="bi bi-trash3",
                                                   style={"fontSize": "16px", "marginRight": "4px"},
                                                   **{"aria-hidden": "true"}),
                                            "Supprimer réservations",
                                        ],
                                        id="btn-danger-reservations",
                                        color="danger",
                                        outline=True,
                                        size="sm",
                                    ),
                                ]),
                                className="h-100 shadow-sm",
                                style={"borderColor": COLOR_DANGER, "borderWidth": "1px"},
                            ),
                        ], md=4),
                        dbc.Col([
                            dbc.Card(
                                dbc.CardBody([
                                    html.H6(
                                        [
                                            html.I(className="bi bi-person-x",
                                                   style={"fontSize": "18px", "marginRight": "6px"},
                                                   **{"aria-hidden": "true"}),
                                            "Supprimer les occupations",
                                        ],
                                        className="mb-2",
                                    ),
                                    html.P("Supprime toutes les occupations et libère les chambres occupées.",
                                           className="text-muted small mb-3"),
                                    dbc.Button(
                                        [
                                            html.I(className="bi bi-trash3",
                                                   style={"fontSize": "16px", "marginRight": "4px"},
                                                   **{"aria-hidden": "true"}),
                                            "Supprimer occupations",
                                        ],
                                        id="btn-danger-occupations",
                                        color="danger",
                                        outline=True,
                                        size="sm",
                                    ),
                                ]),
                                className="h-100 shadow-sm",
                                style={"borderColor": COLOR_DANGER, "borderWidth": "1px"},
                            ),
                        ], md=4),
                        dbc.Col([
                            dbc.Card(
                                dbc.CardBody([
                                    html.H6(
                                        [
                                            html.I(className="bi bi-trash3",
                                                   style={"fontSize": "18px", "marginRight": "6px"},
                                                   **{"aria-hidden": "true"}),
                                            "Supprimer TOUTES les données",
                                        ],
                                        className="mb-2",
                                    ),
                                    html.P("Supprime réservations, occupations et journal. Les chambres restent.",
                                           className="text-muted small mb-3"),
                                    dbc.Button(
                                        [
                                            html.I(className="bi bi-trash3",
                                                   style={"fontSize": "16px", "marginRight": "4px"},
                                                   **{"aria-hidden": "true"}),
                                            "Supprimer TOUTES les données",
                                        ],
                                        id="btn-danger-all",
                                        color="danger",
                                        size="sm",
                                    ),
                                ]),
                                className="h-100 shadow-sm",
                                style={"borderColor": COLOR_DANGER, "borderWidth": "2px",
                                       "backgroundColor": "#fdedec"},
                            ),
                        ], md=4),
                    ], className="mb-4"),

                    # Bouton régénérer
                    dbc.Row([
                        dbc.Col([
                            dbc.Button(
                                [
                                    html.I(className="bi bi-arrow-clockwise",
                                           style={"fontSize": "16px", "marginRight": "6px"},
                                           **{"aria-hidden": "true"}),
                                    "Régénérer les données fictives",
                                ],
                                id="btn-regenerer-donnees",
                                color="warning",
                                size="sm",
                            ),
                        ], width="auto"),
                    ], className="mb-3"),

                    # Message de retour zone de danger
                    html.Div(id="danger-message", className="mb-2"),

                    # Modal de confirmation pour suppression totale
                    dbc.Modal(
                        [
                            dbc.ModalHeader(
                                dbc.ModalTitle(
                                    html.Span([
                                        html.I(className="bi bi-exclamation-octagon",
                                               style={"fontSize": "20px", "marginRight": "8px",
                                                      "color": COLOR_DANGER},
                                               **{"aria-hidden": "true"}),
                                        "Confirmation requise",
                                    ])
                                ),
                                style={"backgroundColor": "#fdedec", "borderColor": COLOR_DANGER},
                            ),
                            dbc.ModalBody([
                                html.P(
                                    "Vous êtes sur le point de supprimer TOUTES les données de l'application. "
                                    "Cette action est irréversible.",
                                    className="mb-3",
                                    style={"fontWeight": "bold", "color": COLOR_DANGER},
                                ),
                                html.P(
                                    'Tapez "CONFIRM" pour confirmer la suppression :',
                                    className="mb-2",
                                ),
                                dbc.Input(
                                    id="danger-confirm-input",
                                    type="text",
                                    placeholder='Tapez CONFIRM ici...',
                                    autoComplete="off",
                                ),
                            ]),
                            dbc.ModalFooter([
                                dbc.Button(
                                    "Annuler",
                                    id="btn-danger-cancel",
                                    color="secondary",
                                    size="sm",
                                    className="me-2",
                                ),
                                dbc.Button(
                                    [
                                        html.I(className="bi bi-trash3",
                                               style={"fontSize": "16px", "marginRight": "4px"},
                                               **{"aria-hidden": "true"}),
                                        "Supprimer tout",
                                    ],
                                    id="btn-danger-confirm",
                                    color="danger",
                                    size="sm",
                                    disabled=True,
                                    className="btn-confirm",
                                ),
                            ]),
                        ],
                        id="modal-danger-confirm",
                        is_open=False,
                        centered=True,
                        backdrop="static",
                        className="modal-confirm",
                    ),
                ]),
                className="mt-3 shadow-sm",
            )
        ],
    )

    # ---- Layout principal ----
    return html.Div([
        dbc.Container([
            # En-tête de page
            dbc.Row([
                dbc.Col([
                    html.H2([
                        html.I(className="bi bi-gear",
                               style={"fontSize": "28px", "marginRight": "10px",
                                      "color": COLOR_PRIMARY},
                               **{"aria-hidden": "true"}),
                        "Administration",
                    ], className="mb-1"),
                    html.P("Gestion des chambres, prix et données du système",
                           className="text-muted mb-3"),
                ], width=12),
            ]),

            # Onglets
            dbc.Tabs(
                id="tabs-administration",
                children=[
                    tab_gestion_chambres,
                    tab_modifier_prix,
                    tab_zone_danger,
                ],
                active_tab="tab-gestion-chambres",
                style={"marginBottom": "0"},
            ),
        ], fluid=True),
    ])


# ===================== CALLBACKS =====================

# ---- 1. Mise à jour du tableau des chambres ----
@dash.callback(
    Output("table-chambres", "children"),
    Input("tabs-administration", "active_tab"),
)
def update_table_chambres(active_tab):
    """Rafraîchit le tableau des chambres à chaque activation de l'onglet."""
    try:
        chambres = db.get_all_chambres()
        if not chambres:
            return html.Tr(html.Td("Aucune chambre enregistrée.", colSpan=5,
                                    className="text-center text-muted"))

        # En-tête du tableau
        header = html.Thead(html.Tr([
            html.Th("ID", **{"data-sort": "id"},
                    style={"width": "8%", "backgroundColor": COLOR_PRIMARY, "color": "white"}),
            html.Th("Numéro", **{"data-sort": "numero"},
                    style={"width": "15%", "backgroundColor": COLOR_PRIMARY, "color": "white"}),
            html.Th("Type", **{"data-sort": "type"},
                    style={"width": "20%", "backgroundColor": COLOR_PRIMARY, "color": "white"}),
            html.Th("Prix", **{"data-sort": "prix"},
                    style={"width": "22%", "backgroundColor": COLOR_PRIMARY, "color": "white"}),
            html.Th("État", **{"data-sort": "etat"},
                    style={"width": "20%", "backgroundColor": COLOR_PRIMARY, "color": "white"}),
        ]))

        # Lignes du tableau
        rows = []
        for ch in chambres:
            # Couleur de l'état
            etat_colors = {
                "libre": COLOR_SUCCESS,
                "occupee": COLOR_DANGER,
                "reservee": COLOR_WARNING,
                "maintenance": "#8e44ad",
                "nettoyage": "#3498db",
            }
            etat_color = etat_colors.get(ch["etat"], "#95a5a6")

            etat_badge = dbc.Badge(
                ch["etat"].capitalize(),
                color="",
                pill=True,
                style={"backgroundColor": etat_color, "color": "white",
                       "fontSize": "0.8rem"},
            )

            rows.append(html.Tr([
                html.Td(ch["id"]),
                html.Td(html.Strong(ch["numero"])),
                html.Td(ch["type"]),
                html.Td(_format_prix(ch["prix"]), className="col-montant"),
                html.Td(etat_badge),
            ], id={"type": "row-chambre", "index": ch["id"]},
                style={"cursor": "pointer"},
                n_clicks=0))

        body = html.Tbody(rows)
        return [header, body]

    except Exception as e:
        logger.error("Erreur update_table_chambres : %s", e)
        return html.Tr(html.Td(f"Erreur de chargement : {e}", colSpan=5,
                                className="text-center text-danger"))


# ---- 2. Sélection d'une chambre dans le tableau ----
@dash.callback(
    Output("adm-numero", "value"),
    Output("adm-type", "value"),
    Output("adm-prix", "value"),
    Output("adm-chambre-id", "children"),
    Output("btn-modifier-chambre", "disabled"),
    Output("btn-supprimer-chambre", "disabled"),
    Input({"type": "row-chambre", "index": ALL}, "n_clicks"),
    State({"type": "row-chambre", "index": ALL}, "id"),
    prevent_initial_call=True,
)
def on_chambre_selected(n_clicks, row_ids):
    """Remplit le formulaire quand une ligne est cliquée et active les boutons Modifier/Supprimer."""
    try:
        if not n_clicks or all(n == 0 for n in n_clicks):
            return "", "Standard", None, None, True, True

        # Trouver la ligne cliquée
        ctx = callback_context
        if not ctx.triggered:
            return "", "Standard", None, None, True, True

        # Extraire l'ID de la chambre depuis l'ID du composant
        triggered_id = ctx.triggered[0]["prop_id"]
        # Format : '{"type":"row-chambre","index":N}.n_clicks'
        import json
        id_str = triggered_id.rsplit(".n_clicks", 1)[0]
        comp_id = json.loads(id_str)
        chambre_id = comp_id["index"]

        chambre = db.get_chambre_by_id(chambre_id)
        if not chambre:
            return "", "Standard", None, None, True, True

        return (
            chambre["numero"],
            chambre["type"],
            chambre["prix"],
            chambre_id,
            False,  # Activer le bouton Modifier
            False,  # Activer le bouton Supprimer
        )

    except Exception as e:
        logger.error("Erreur on_chambre_selected : %s", e)
        return "", "Standard", None, None, True, True


# ---- 3. Ajouter une chambre ----
@dash.callback(
    Output("adm-message-chambre", "children"),
    Output("table-chambres", "children", allow_duplicate=True),
    Output("global-refresh", "data", allow_duplicate=True),
    Input("btn-ajouter-chambre", "n_clicks"),
    State("adm-numero", "value"),
    State("adm-type", "value"),
    State("adm-prix", "value"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def ajouter_chambre(n_clicks, numero, ctype, prix, auth_state):
    """Ajoute une nouvelle chambre dans la base de données."""
    try:
        if not auth_state or not auth_state.get("authenticated"):
            return dbc.Alert("Vous devez être connecté pour effectuer cette action.",
                             color="warning"), dash.no_update, dash.no_update

        if not n_clicks:
            return dash.no_update, dash.no_update, dash.no_update

        # Validations
        if not numero or not numero.strip():
            return dbc.Alert("Le numéro de chambre est obligatoire.", color="warning"), dash.no_update, dash.no_update

        if not prix or float(prix) <= 0:
            return dbc.Alert("Le prix doit être strictement positif.", color="warning"), dash.no_update, dash.no_update

        # Appel DB
        success, message = db.ajouter_chambre(numero.strip(), ctype, float(prix))

        if success:
            utilisateur = auth_state.get("username", "system")
            db.enregistrer_action(utilisateur, "ajout_chambre",
                                  f"Chambre {numero.strip()} ajoutée ({ctype}, {prix} Ar)")
            # Réinitialiser le formulaire
            alert = dbc.Alert(
                [
                    html.I(className="bi bi-check-circle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="success")
            from datetime import datetime as _dt
            return alert, dash.no_update, _dt.now().isoformat()  # Le tableau sera mis à jour par le callback dédié
        else:
            return dbc.Alert(
                [
                    html.I(className="bi bi-exclamation-triangle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="danger"), dash.no_update, dash.no_update

    except Exception as e:
        logger.error("Erreur ajouter_chambre : %s", e)
        return dbc.Alert(f"Erreur : {e}", color="danger"), dash.no_update, dash.no_update


# ---- 4. Modifier une chambre ----
@dash.callback(
    Output("adm-message-chambre", "children", allow_duplicate=True),
    Output("table-chambres", "children", allow_duplicate=True),
    Input("btn-modifier-chambre", "n_clicks"),
    State("adm-chambre-id", "children"),
    State("adm-numero", "value"),
    State("adm-type", "value"),
    State("adm-prix", "value"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def modifier_chambre(n_clicks, chambre_id, numero, ctype, prix, auth_state):
    """Modifie une chambre existante sélectionnée."""
    try:
        if not auth_state or not auth_state.get("authenticated"):
            return dbc.Alert("Vous devez être connecté pour effectuer cette action.",
                             color="warning"), dash.no_update

        if not n_clicks:
            return dash.no_update, dash.no_update

        if not chambre_id:
            return dbc.Alert("Sélectionnez une chambre à modifier.", color="warning"), dash.no_update

        # Validations
        if not numero or not numero.strip():
            return dbc.Alert("Le numéro de chambre est obligatoire.", color="warning"), dash.no_update

        if not prix or float(prix) <= 0:
            return dbc.Alert("Le prix doit être strictement positif.", color="warning"), dash.no_update

        # Appel DB
        success, message = db.modifier_chambre(chambre_id, numero.strip(), ctype, float(prix))

        if success:
            utilisateur = auth_state.get("username", "system")
            db.enregistrer_action(utilisateur, "modification_chambre",
                                  f"Chambre ID {chambre_id} modifiée ({numero.strip()}, {ctype}, {prix} Ar)")
            return dbc.Alert(
                [
                    html.I(className="bi bi-check-circle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="success"), dash.no_update
        else:
            return dbc.Alert(
                [
                    html.I(className="bi bi-exclamation-triangle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="danger"), dash.no_update

    except Exception as e:
        logger.error("Erreur modifier_chambre : %s", e)
        return dbc.Alert(f"Erreur : {e}", color="danger"), dash.no_update


# ---- 5. Supprimer une chambre ----
@dash.callback(
    Output("adm-message-chambre", "children", allow_duplicate=True),
    Output("table-chambres", "children", allow_duplicate=True),
    Output("adm-numero", "value", allow_duplicate=True),
    Output("adm-type", "value", allow_duplicate=True),
    Output("adm-prix", "value", allow_duplicate=True),
    Output("adm-chambre-id", "children", allow_duplicate=True),
    Output("btn-modifier-chambre", "disabled", allow_duplicate=True),
    Output("btn-supprimer-chambre", "disabled", allow_duplicate=True),
    Input("btn-supprimer-chambre", "n_clicks"),
    State("adm-chambre-id", "children"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def supprimer_chambre(n_clicks, chambre_id, auth_state):
    """Supprime une chambre sélectionnée (uniquement si libre)."""
    try:
        if not auth_state or not auth_state.get("authenticated"):
            return (dbc.Alert("Vous devez être connecté pour effectuer cette action.",
                              color="warning"),
                    dash.no_update, dash.no_update, dash.no_update, dash.no_update,
                    dash.no_update, True, True)

        if not n_clicks:
            return (dash.no_update, dash.no_update, dash.no_update, dash.no_update,
                    dash.no_update, dash.no_update, dash.no_update, dash.no_update)

        if not chambre_id:
            return (dbc.Alert("Sélectionnez une chambre à supprimer.", color="warning"),
                    dash.no_update, dash.no_update, dash.no_update, dash.no_update,
                    dash.no_update, dash.no_update, dash.no_update)

        # Appel DB (la fonction vérifie que la chambre est libre)
        success, message = db.supprimer_chambre(chambre_id)

        if success:
            utilisateur = auth_state.get("username", "system")
            db.enregistrer_action(utilisateur, "suppression_chambre",
                                  f"Chambre ID {chambre_id} supprimée")
            # Réinitialiser le formulaire
            return (dbc.Alert(
                [
                    html.I(className="bi bi-check-circle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="success"),
                dash.no_update, "", "Standard", None, None, True, True)
        else:
            return (dbc.Alert(
                [
                    html.I(className="bi bi-exclamation-triangle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="danger"),
                dash.no_update, dash.no_update, dash.no_update, dash.no_update,
                dash.no_update, dash.no_update, dash.no_update)

    except Exception as e:
        logger.error("Erreur supprimer_chambre : %s", e)
        return (dbc.Alert(f"Erreur : {e}", color="danger"),
                dash.no_update, dash.no_update, dash.no_update, dash.no_update,
                dash.no_update, dash.no_update, dash.no_update)


# ---- 6. Mise à jour du dropdown des chambres (onglet Prix) ----
@dash.callback(
    Output("prix-chambre", "options"),
    Input("tabs-administration", "active_tab"),
)
def update_prix_chambre_dropdown(active_tab):
    """Peuple le dropdown des chambres avec numéro, type et prix actuel."""
    try:
        chambres = db.get_all_chambres()
        options = []
        for ch in chambres:
            label = f"{ch['numero']} - {ch['type']} ({_format_prix(ch['prix'])})"
            options.append({"label": label, "value": ch["id"]})
        return options

    except Exception as e:
        logger.error("Erreur update_prix_chambre_dropdown : %s", e)
        return []


# ---- 7. Affichage du prix actuel quand une chambre est sélectionnée ----
@dash.callback(
    Output("prix-actuel-display", "children"),
    Input("prix-chambre", "value"),
)
def update_prix_actuel(chambre_id):
    """Affiche le prix actuel de la chambre sélectionnée dans le dropdown."""
    try:
        if not chambre_id:
            return "—"

        chambre = db.get_chambre_by_id(chambre_id)
        if not chambre:
            return "—"

        return _format_prix(chambre["prix"])

    except Exception as e:
        logger.error("Erreur update_prix_actuel : %s", e)
        return "—"


# ---- 8. Modifier le prix d'une chambre ----
@dash.callback(
    Output("prix-message", "children"),
    Output("prix-chambre", "options", allow_duplicate=True),
    Output("prix-actuel-display", "children", allow_duplicate=True),
    Output("prix-nouveau", "value"),
    Input("btn-modifier-prix", "n_clicks"),
    State("prix-chambre", "value"),
    State("prix-nouveau", "value"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def modifier_prix(n_clicks, chambre_id, nouveau_prix, auth_state):
    """Met à jour le prix d'une chambre après validation."""
    try:
        if not auth_state or not auth_state.get("authenticated"):
            return dbc.Alert("Vous devez être connecté pour effectuer cette action.",
                             color="warning"), dash.no_update, dash.no_update, dash.no_update

        if not n_clicks:
            return dash.no_update, dash.no_update, dash.no_update, dash.no_update

        if not chambre_id:
            return (dbc.Alert("Sélectionnez une chambre.", color="warning"),
                    dash.no_update, dash.no_update, dash.no_update)

        # Validation du prix
        if not nouveau_prix or float(nouveau_prix) <= 0:
            return (dbc.Alert("Le nouveau prix doit être strictement positif.", color="warning"),
                    dash.no_update, dash.no_update, dash.no_update)

        # Appel DB
        success, message = db.modifier_prix_chambre(chambre_id, float(nouveau_prix))

        if success:
            utilisateur = auth_state.get("username", "system")
            chambre = db.get_chambre_by_id(chambre_id)
            db.enregistrer_action(utilisateur, "modification_prix",
                                  f"Prix chambre {chambre['numero'] if chambre else chambre_id} "
                                  f"modifié à {_format_prix(nouveau_prix)}")

            # Rafraîchir les options du dropdown et l'affichage du prix
            chambres = db.get_all_chambres()
            options = []
            for ch in chambres:
                label = f"{ch['numero']} - {ch['type']} ({_format_prix(ch['prix'])})"
                options.append({"label": label, "value": ch["id"]})

            nouveau_prix_affiche = _format_prix(nouveau_prix)

            return (dbc.Alert(
                [
                    html.I(className="bi bi-check-circle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="success"),
                options,
                nouveau_prix_affiche,
                None)  # Réinitialiser le champ nouveau prix
        else:
            return (dbc.Alert(
                [
                    html.I(className="bi bi-exclamation-triangle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="danger"),
                dash.no_update, dash.no_update, dash.no_update)

    except Exception as e:
        logger.error("Erreur modifier_prix : %s", e)
        return (dbc.Alert(f"Erreur : {e}", color="danger"),
                dash.no_update, dash.no_update, dash.no_update)


# ---- 9. Supprimer toutes les réservations ----
@dash.callback(
    Output("danger-message", "children", allow_duplicate=True),
    Input("btn-danger-reservations", "n_clicks"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def supprimer_reservations(n_clicks, auth_state):
    """Supprime toutes les réservations de la base de données."""
    try:
        if not auth_state or not auth_state.get("authenticated"):
            return dbc.Alert("Vous devez être connecté pour effectuer cette action.",
                             color="warning")

        if not n_clicks:
            return dash.no_update

        utilisateur = auth_state.get("username", "system")
        success, message = db.supprimer_toutes_reservations(utilisateur)

        if success:
            return dbc.Alert(
                [
                    html.I(className="bi bi-check-circle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="success")
        else:
            return dbc.Alert(
                [
                    html.I(className="bi bi-exclamation-triangle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="danger")

    except Exception as e:
        logger.error("Erreur supprimer_reservations : %s", e)
        return dbc.Alert(f"Erreur : {e}", color="danger")


# ---- 10. Supprimer toutes les occupations ----
@dash.callback(
    Output("danger-message", "children", allow_duplicate=True),
    Input("btn-danger-occupations", "n_clicks"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def supprimer_occupations(n_clicks, auth_state):
    """Supprime toutes les occupations de la base de données."""
    try:
        if not auth_state or not auth_state.get("authenticated"):
            return dbc.Alert("Vous devez être connecté pour effectuer cette action.",
                             color="warning")

        if not n_clicks:
            return dash.no_update

        utilisateur = auth_state.get("username", "system")
        success, message = db.supprimer_toutes_occupations(utilisateur)

        if success:
            return dbc.Alert(
                [
                    html.I(className="bi bi-check-circle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="success")
        else:
            return dbc.Alert(
                [
                    html.I(className="bi bi-exclamation-triangle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="danger")

    except Exception as e:
        logger.error("Erreur supprimer_occupations : %s", e)
        return dbc.Alert(f"Erreur : {e}", color="danger")


# ---- 11. Supprimer TOUTES les données (via modal de confirmation) ----
@dash.callback(
    Output("danger-message", "children", allow_duplicate=True),
    Input("btn-danger-confirm", "n_clicks"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def supprimer_toutes_donnees(n_clicks, auth_state):
    """Supprime toutes les données (réservations, occupations, journal).
    Nécessite la confirmation via le modal (CONFIRM)."""
    try:
        if not auth_state or not auth_state.get("authenticated"):
            return dbc.Alert("Vous devez être connecté pour effectuer cette action.",
                             color="warning")

        if not n_clicks:
            return dash.no_update

        utilisateur = auth_state.get("username", "system")
        success, message = db.supprimer_toutes_donnees(utilisateur)

        if success:
            return dbc.Alert(
                [
                    html.I(className="bi bi-check-circle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="success")
        else:
            return dbc.Alert(
                [
                    html.I(className="bi bi-exclamation-triangle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="danger")

    except Exception as e:
        logger.error("Erreur supprimer_toutes_donnees : %s", e)
        return dbc.Alert(f"Erreur : {e}", color="danger")


# ---- 12. Gestion du modal de confirmation ----
@dash.callback(
    Output("modal-danger-confirm", "is_open"),
    Output("danger-confirm-input", "value"),
    Input("btn-danger-all", "n_clicks"),
    Input("btn-danger-confirm", "n_clicks"),
    Input("btn-danger-cancel", "n_clicks"),
    State("modal-danger-confirm", "is_open"),
    prevent_initial_call=True,
)
def toggle_confirm_modal(n_all, n_confirm, n_cancel, is_open):
    """Ouvre le modal de confirmation quand on clique sur 'Supprimer TOUTES les données'.
    Ferme le modal sur confirmation ou annulation."""
    try:
        ctx = callback_context
        if not ctx.triggered:
            return is_open, dash.no_update

        triggered_id = ctx.triggered[0]["prop_id"]

        if "btn-danger-all" in triggered_id:
            # Ouvrir le modal et réinitialiser le champ de confirmation
            return True, ""

        if "btn-danger-cancel" in triggered_id:
            # Fermer le modal et réinitialiser le champ
            return False, ""

        if "btn-danger-confirm" in triggered_id:
            # Fermer le modal après confirmation et réinitialiser le champ
            return False, ""

        return is_open, dash.no_update

    except Exception as e:
        logger.error("Erreur toggle_confirm_modal : %s", e)
        return is_open, dash.no_update


# ---- 13. Régénérer les données fictives ----
@dash.callback(
    Output("danger-message", "children", allow_duplicate=True),
    Input("btn-regenerer-donnees", "n_clicks"),
    State("auth-store", "data"),
    prevent_initial_call=True,
)
def regenerer_donnees(n_clicks, auth_state):
    """Régénère les données fictives (supprime tout puis réinsère)."""
    try:
        if not auth_state or not auth_state.get("authenticated"):
            return dbc.Alert("Vous devez être connecté pour effectuer cette action.",
                             color="warning")

        if not n_clicks:
            return dash.no_update

        utilisateur = auth_state.get("username", "system")
        success, message = db.regenerer_donnees_fictives(utilisateur)

        if success:
            return dbc.Alert(
                [
                    html.I(className="bi bi-check-circle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="success")
        else:
            return dbc.Alert(
                [
                    html.I(className="bi bi-exclamation-triangle",
                           style={"fontSize": "16px", "marginRight": "6px"},
                           **{"aria-hidden": "true"}),
                    message,
                ],
                color="danger")

    except Exception as e:
        logger.error("Erreur regenerer_donnees : %s", e)
        return dbc.Alert(f"Erreur : {e}", color="danger")


# ---- 14. Vérification du texte de confirmation ----
@dash.callback(
    Output("btn-danger-confirm", "disabled"),
    Input("danger-confirm-input", "value"),
)
def verify_confirm_text(value):
    """Active le bouton de confirmation uniquement quand l'utilisateur tape 'CONFIRM'."""
    try:
        if not value:
            return True
        return value.strip().upper() != "CONFIRM"
    except Exception as e:
        logger.error("Erreur verify_confirm_text : %s", e)
        return True
