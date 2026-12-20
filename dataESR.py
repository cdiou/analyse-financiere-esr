##########################################################################################
# BLOC 1 : IMPORTS, CONFIGURATION DE PAGE ET FORMATAGE
##########################################################################################

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import json
import os
import io
from datetime import datetime
import subprocess
from zoneinfo import ZoneInfo

st.set_page_config(page_title="Indicateurs Financiers ESR", page_icon="📊", layout="wide")

st.html(
    """
    <style>
    /* Taille et style de tous les onglets */
    [data-testid="stTabs"] [role="tab"] * {
        font-size: 20px !important;
        font-weight: 600 !important;
    }

    /* Couleur du texte et fond léger de l'onglet actif */
    [data-testid="stTabs"] [role="tab"][aria-selected="true"] {
        background-color: rgba(0, 104, 201, 0.1) !important;
        border-radius: 8px 8px 0 0 !important;
    }
    [data-testid="stTabs"] [role="tab"][aria-selected="true"] * {
        color: #0068c9 !important;
    }

    /* Couleur de la barre inférieure de l'onglet actif */
    [data-testid="stTabs"] [data-baseweb="tab-highlight"] {
        background-color: #0068c9 !important;
        height: 3px !important;
    }
    </style>
    """
)

FICHIER_JSON = "fr-esr-operateurs-indicateurs-financiers.json"
CONFIG_FILE = "config_etablissements.json"
INIT_CONFIG_FILE = "config_etablissements_init.json"

def formater_abrege(val, unite=""):
    if pd.isna(val):
        return ""
    if unite == "%":
        return f"{val:.1f} %".replace(".", ",")
    if unite == "j":
        return f"{val:.1f} j".replace(".", ",")
    abs_val = abs(val)
    if abs_val >= 1_000_000_000:
        return f"{val / 1_000_000_000:.1f} Md".replace(".", ",")
    elif abs_val >= 1_000_000:
        return f"{val / 1_000_000:.1f} M".replace(".", ",")
    elif abs_val >= 1_000:
        return f"{val / 1_000:.1f} k".replace(".", ",")
    else:
        return f"{val:.1f}".replace(".", ",")



##########################################################################################
# BLOC 2 : GESTION DU FICHIER DE CONFIGURATION PERSISTANTE
##########################################################################################

DEFAULT_EXPANDERS = {
    "exp_maj_fichier": False,
    "exp_gestion_listes": False,
    "exp_alliances": True,
    "exp_groupes": False,
    "exp_typologies": False,
    "exp_periode": True,
}

def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

def ensure_config_defaults(data):
    data.setdefault("checkboxes", {})
    data.setdefault("nb_top", 15)
    data.setdefault("top_univ_seulement", True)
    data.setdefault("orientation_barres", "Horizontale")
    data.setdefault("afficher_valeurs", False)
    data.setdefault("indicateurs_choisis", ["resultat_net_comptable"])
    if "expanders" not in data:
        data["expanders"] = DEFAULT_EXPANDERS.copy()
    else:
        for k_def, v_def in DEFAULT_EXPANDERS.items():
            data["expanders"].setdefault(k_def, v_def)
    return data

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return ensure_config_defaults(json.load(f))
        except Exception as e:
            st.sidebar.error(f"Erreur de lecture de {CONFIG_FILE} : {e}")

    if os.path.exists(INIT_CONFIG_FILE):
        try:
            with open(INIT_CONFIG_FILE, "r", encoding="utf-8") as f:
                init_data = ensure_config_defaults(json.load(f))
            save_config(init_data)
            return init_data
        except Exception as e:
            st.sidebar.error(f"Erreur de lecture de {INIT_CONFIG_FILE} : {e}")

    fallback = ensure_config_defaults({
        "alliances": {"udice": [], "initiative": [], "auref": [], "anvpca": []},
        "groupes": {"superieur": [], "groupe_1": [], "groupe_2": []},
        "typologies": {"avec_sante": [], "sans_sante": [], "sciences_med": [], "droit_eco": [], "lettres_shs": []},
        "etab_mis_en_evidence": "Aucune",
        "periode_analyse": None,
    })
    save_config(fallback)
    return fallback

config = load_config()

def section_toggle_persistante(label, exp_key):
    etat_fichier = config.get("expanders", {}).get(exp_key, DEFAULT_EXPANDERS.get(exp_key, False))
    
    def on_toggle_change():
        cfg_fraiche = load_config()
        cfg_fraiche.setdefault("expanders", DEFAULT_EXPANDERS.copy())
        cfg_fraiche["expanders"][exp_key] = st.session_state[exp_key]
        save_config(cfg_fraiche)

    return st.sidebar.toggle(
        f"**{label}**",
        value=etat_fichier,
        key=exp_key,
        on_change=on_toggle_change
    )

##########################################################################################
# BLOC 3 : CHARGEMENT DES DONNÉES JSON, EN-TÊTE ET UPLOAD SIDEBAR
##########################################################################################

import subprocess
from zoneinfo import ZoneInfo

TZ_PARIS = ZoneInfo("Europe/Paris")

def get_date_commit_script():
    try:
        ts = subprocess.check_output(
            ["git", "log", "-1", "--format=%ct", os.path.basename(__file__)],
            stderr=subprocess.DEVNULL
        ).decode("utf-8").strip()
        if ts:
            return datetime.fromtimestamp(int(ts), tz=TZ_PARIS).strftime("%d/%m/%Y à %H:%M")
    except Exception:
        pass
    if os.path.exists(__file__):
        return datetime.fromtimestamp(os.path.getmtime(__file__), tz=TZ_PARIS).strftime("%d/%m/%Y à %H:%M")
    return ""

@st.cache_data
def load_api_json_local(mtime):
    if os.path.exists(FICHIER_JSON):
        try:
            with open(FICHIER_JSON, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
            if isinstance(raw_data, list):
                return pd.DataFrame(raw_data)
            elif isinstance(raw_data, dict) and "results" in raw_data:
                return pd.DataFrame(raw_data["results"])
            else:
                st.error("Format de fichier non reconnu.")
                return pd.DataFrame()
        except Exception as e:
            st.error(f"Erreur : {e}")
            return pd.DataFrame()
    return pd.DataFrame()

file_mtime = os.path.getmtime(FICHIER_JSON) if os.path.exists(FICHIER_JSON) else 0
df = load_api_json_local(file_mtime).copy()

st.title("🔎 Analyse multi-indicateurs des opérateurs de l'ESR")

# Date de dépôt enregistrée lors du dernier upload (ou date fichier en secours)
date_donnees_str = config.get("date_import_donnees")
if not date_donnees_str and os.path.exists(FICHIER_JSON):
    date_donnees_str = datetime.fromtimestamp(file_mtime, tz=TZ_PARIS).strftime("%d/%m/%Y à %H:%M")

info_donnees = (
    f"📅 **Données importées le :** {date_donnees_str}"
    if date_donnees_str
    else "📅 **Aucun fichier de données chargé**"
)

date_script_str = get_date_commit_script()
info_code = f"🛠️ **Script (commit GitHub) :** {date_script_str}" if date_script_str else ""

st.caption(f"{info_donnees}  |  {info_code}" if info_code else info_donnees)

if not os.path.exists(FICHIER_JSON):
    st.info("👋 Bienvenue ! Activez « 🔄 Mise à jour du fichier » dans la barre latérale pour charger les données.")

if section_toggle_persistante("🔄 Mise à jour du fichier", "exp_maj_fichier"):
    url_ministere = "https://enseignementsup-recherche.gouv.fr"
    st.sidebar.link_button("🌐 1. Télécharger via le Navigateur", url_ministere, use_container_width=True)
    fichier_uploade = st.sidebar.file_uploader("2. Glissez le fichier JSON reçu ici :", type=["json"])

    if fichier_uploade is not None:
        try:
            contenu_json = json.load(fichier_uploade)
            with open(FICHIER_JSON, "w", encoding="utf-8") as f:
                json.dump(contenu_json, f, ensure_ascii=False)
            
            # Sauvegarde de la date exacte de l'envoi dans config_etablissements.json
            cfg_fraiche = load_config()
            cfg_fraiche["date_import_donnees"] = datetime.now(TZ_PARIS).strftime("%d/%m/%Y à %H:%M")
            save_config(cfg_fraiche)

            st.sidebar.success("🎉 Fichier enregistré avec succès !")
            st.cache_data.clear()
            st.rerun()
        except Exception as e:
            st.sidebar.error(f"Fichier JSON invalide : {e}")

##########################################################################################
# BLOC 4 : PRÉPARATION DU DATAFRAME ET ÉDITION DES LISTES DE GROUPES (SIDEBAR)
##########################################################################################

if not df.empty:
    col_etab = "etablissement_lib"
    col_annee = "exercice"
    df[col_annee] = pd.to_numeric(df[col_annee], errors='coerce')
    df = df.dropna(subset=[col_annee])
    df[col_annee] = df[col_annee].astype(int)
    
    liste_etab = sorted(df[col_etab].dropna().unique())

    st.sidebar.header("🎯 Filtres et Paramètres")

    if section_toggle_persistante("🛠️ Gérer les listes d'établissements", "exp_gestion_listes"):
        st.sidebar.caption("Les changements sont mémorisés d'une session à l'autre.")
        
        if st.sidebar.button("🔄 Recharger les listes par défaut", type="secondary", use_container_width=True):
            if os.path.exists(INIT_CONFIG_FILE):
                try:
                    with open(INIT_CONFIG_FILE, "r", encoding="utf-8") as f:
                        init_data = ensure_config_defaults(json.load(f))
                    save_config(init_data)
                    for k in DEFAULT_EXPANDERS.keys():
                        st.session_state.pop(k, None)
                    st.session_state.pop("cb_states", None)
                    st.session_state.pop("ms_etabs", None)
                    st.sidebar.success("Listes rechargées !")
                    st.rerun()
                except Exception as e:
                    st.sidebar.error(f"Erreur lors du rechargement : {e}")
            else:
                st.sidebar.error(f"Fichier {INIT_CONFIG_FILE} introuvable.")
        
        st.sidebar.subheader("Alliances")
        cfg_udice = st.sidebar.multiselect("Udice", liste_etab, default=config["alliances"].get("udice", []))
        cfg_init = st.sidebar.multiselect("L'Initiative", liste_etab, default=config["alliances"].get("initiative", []))
        cfg_auref = st.sidebar.multiselect("Auref", liste_etab, default=config["alliances"].get("auref", []))
        cfg_anvpca = st.sidebar.multiselect("ANVPCA", liste_etab, default=config["alliances"].get("anvpca", []))
        
        st.sidebar.subheader("Groupes (Code Éduc.)")
        cfg_sup = st.sidebar.multiselect("Groupe Supérieur", liste_etab, default=config["groupes"].get("superieur", []))
        cfg_g1 = st.sidebar.multiselect("Groupe I", liste_etab, default=config["groupes"].get("groupe_1", []))
        cfg_g2 = st.sidebar.multiselect("Groupe II", liste_etab, default=config["groupes"].get("groupe_2", []))
        
        st.sidebar.subheader("Typologies")
        cfg_sante = st.sidebar.multiselect("Avec santé", liste_etab, default=config["typologies"].get("avec_sante", []))
        cfg_sans = st.sidebar.multiselect("Sans santé", liste_etab, default=config["typologies"].get("sans_sante", []))
        cfg_sci = st.sidebar.multiselect("Scientifique/Médicale", liste_etab, default=config["typologies"].get("sciences_med", []))
        cfg_droit = st.sidebar.multiselect("Droit et économie", liste_etab, default=config["typologies"].get("droit_eco", []))
        cfg_lettres = st.sidebar.multiselect("Lettres et SHS", liste_etab, default=config["typologies"].get("lettres_shs", []))
        
        if st.sidebar.button("💾 Enregistrer ces listes", type="primary", use_container_width=True):
            config["alliances"] = {"udice": cfg_udice, "initiative": cfg_init, "auref": cfg_auref, "anvpca": cfg_anvpca}
            config["groupes"] = {"superieur": cfg_sup, "groupe_1": cfg_g1, "groupe_2": cfg_g2}
            config["typologies"] = {"avec_sante": cfg_sante, "sans_sante": cfg_sans, "sciences_med": cfg_sci, "droit_eco": cfg_droit, "lettres_shs": cfg_lettres}
            save_config(config)
            st.sidebar.success("Listes mises à jour !")
            st.rerun()

##########################################################################################
# BLOC 5 : LOGIQUE DYNAMIQUE DE SÉLECTION (ALLIANCES / GROUPES / AJOUTS MANUELS)
##########################################################################################

    checkbox_keys = [
        "cb_udice", "cb_init", "cb_auref", "cb_anvpca",
        "cb_sup", "cb_g1", "cb_g2",
        "cb_sante", "cb_sans", "cb_sci", "cb_droit", "cb_lettres"
    ]

    map_noms_valides = {e.strip(): e for e in liste_etab}

    def filtrer_valides(liste_brute):
        return [map_noms_valides[e.strip()] for e in liste_brute if e.strip() in map_noms_valides]

    def get_mapping_groupes(cfg_actuelle):
        return {
            "cb_udice": filtrer_valides(cfg_actuelle["alliances"].get("udice", [])),
            "cb_init": filtrer_valides(cfg_actuelle["alliances"].get("initiative", [])),
            "cb_auref": filtrer_valides(cfg_actuelle["alliances"].get("auref", [])),
            "cb_anvpca": filtrer_valides(cfg_actuelle["alliances"].get("anvpca", [])),
            "cb_sup": filtrer_valides(cfg_actuelle["groupes"].get("superieur", [])),
            "cb_g1": filtrer_valides(cfg_actuelle["groupes"].get("groupe_1", [])),
            "cb_g2": filtrer_valides(cfg_actuelle["groupes"].get("groupe_2", [])),
            "cb_sante": filtrer_valides(cfg_actuelle["typologies"].get("avec_sante", [])),
            "cb_sans": filtrer_valides(cfg_actuelle["typologies"].get("sans_sante", [])),
            "cb_sci": filtrer_valides(cfg_actuelle["typologies"].get("sciences_med", [])),
            "cb_droit": filtrer_valides(cfg_actuelle["typologies"].get("droit_eco", [])),
            "cb_lettres": filtrer_valides(cfg_actuelle["typologies"].get("lettres_shs", [])),
        }

    if "cb_states" not in st.session_state:
        saved_cb = config.get("checkboxes", {})
        st.session_state["cb_states"] = {k: bool(saved_cb.get(k, False)) for k in checkbox_keys}
        st.session_state["ajouts_manuels"] = set()
        
        mapping_init = get_mapping_groupes(config)
        init_set = set()
        for k, coche in st.session_state["cb_states"].items():
            if coche:
                init_set.update(mapping_init.get(k, []))
        st.session_state["ms_etabs"] = sorted(list(init_set))

    def on_multiselect_change():
        mapping = get_mapping_groupes(config)
        etabs_des_groupes = set()
        for k, coche in st.session_state["cb_states"].items():
            if coche:
                etabs_des_groupes.update(mapping.get(k, []))
        
        selection_actuelle = set(st.session_state.get("ms_etabs", []))
        st.session_state["ajouts_manuels"] = selection_actuelle - etabs_des_groupes

    def on_checkbox_change(changed_key):
        nouvel_etat = bool(st.session_state.get(changed_key, False))
        st.session_state["cb_states"][changed_key] = nouvel_etat

        cfg_fraiche = load_config()
        cfg_fraiche["checkboxes"] = st.session_state["cb_states"].copy()
        save_config(cfg_fraiche)

        if not any(st.session_state["cb_states"].values()):
            st.session_state["ajouts_manuels"] = set()
            st.session_state["ms_etabs"] = []
            return

        mapping = get_mapping_groupes(cfg_fraiche)
        nouvelle_selection = set(st.session_state.get("ajouts_manuels", set()))
        for k, coche in st.session_state["cb_states"].items():
            if coche:
                nouvelle_selection.update(mapping.get(k, []))

        st.session_state["ms_etabs"] = sorted(list(nouvelle_selection))

    def tout_effacer_selection():
        for k in checkbox_keys:
            st.session_state["cb_states"][k] = False
            if k in st.session_state:
                st.session_state[k] = False
        st.session_state["ajouts_manuels"] = set()
        st.session_state["ms_etabs"] = []
        cfg_fraiche = load_config()
        cfg_fraiche["checkboxes"] = st.session_state["cb_states"].copy()
        save_config(cfg_fraiche)


##########################################################################################
# BLOC 6 : WIDGETS DE FILTRAGE ET PÉRIODE (SIDEBAR)
##########################################################################################

    if section_toggle_persistante("🚀 Associations d'universités", "exp_alliances"):
        for k, label_cb in [
            ("cb_udice", "🎓 Alliance Udice"),
            ("cb_init", "✨ Alliance L'Initiative"),
            ("cb_auref", "🏫 Alliance Auref"),
            ("cb_anvpca", "🤝 ANVPCA"),
        ]:
            st.sidebar.checkbox(
                label_cb,
                value=st.session_state["cb_states"].get(k, False),
                key=k,
                on_change=on_checkbox_change,
                args=(k,)
            )
        
    if section_toggle_persistante("🏛️ Groupes - Code de l'éducation", "exp_groupes"):
        for k, label_cb in [
            ("cb_sup", "💎 Groupe Supérieur"),
            ("cb_g1", "🏢 Groupe I"),
            ("cb_g2", "🏫 Groupe II"),
        ]:
            st.sidebar.checkbox(
                label_cb,
                value=st.session_state["cb_states"].get(k, False),
                key=k,
                on_change=on_checkbox_change,
                args=(k,)
            )

    if section_toggle_persistante("🧬 Typologie des établissements", "exp_typologies"):
        for k, label_cb in [
            ("cb_sante", "🩺 Pluridisciplinaire avec santé"),
            ("cb_sans", "🍃 Pluridisciplinaire sans santé"),
            ("cb_sci", "🔬 Scientifique et/ou médicale"),
            ("cb_droit", "⚖️ Tertiaire - Droit et économie"),
            ("cb_lettres", "📚 Tertiaire - Lettres et SHS"),
        ]:
            st.sidebar.checkbox(
                label_cb,
                value=st.session_state["cb_states"].get(k, False),
                key=k,
                on_change=on_checkbox_change,
                args=(k,)
            )

    etabs_selectionnes = st.sidebar.multiselect(
        "Sélection manuelle / ajustement :", 
        options=liste_etab, 
        key="ms_etabs",
        on_change=on_multiselect_change
    )

    if etabs_selectionnes:
        st.sidebar.button(
            "🗑️ Tout effacer",
            on_click=tout_effacer_selection,
            type="secondary",
            use_container_width=True
        )
    
    valeur_stockee = config.get("etab_mis_en_evidence", "Aucune")
    options_surbrillance = ["Aucune"] + etabs_selectionnes
    if valeur_stockee != "Aucune" and valeur_stockee not in options_surbrillance:
        options_surbrillance.append(valeur_stockee)
        
    index_surbrillance = options_surbrillance.index(valeur_stockee) if valeur_stockee in options_surbrillance else 0

    etab_surbrillance = st.sidebar.selectbox(
        "Mettre en évidence l'établissement suivant :",
        options=options_surbrillance,
        index=index_surbrillance,
        key="select_surbrillance"
    )

    if etab_surbrillance != config.get("etab_mis_en_evidence"):
        config["etab_mis_en_evidence"] = etab_surbrillance
        save_config(config)
    
    min_annee, max_annee = int(df[col_annee].min()), int(df[col_annee].max())
    periode_stockee = config.get("periode_analyse")
    if periode_stockee and isinstance(periode_stockee, list) and len(periode_stockee) == 2:
        val_debut = max(min_annee, min(max_annee, periode_stockee[0]))
        val_fin = max(min_annee, min(max_annee, periode_stockee[1]))
        default_periode = (val_debut, val_fin)
    else:
        default_periode = (min_annee, max_annee)

    if section_toggle_persistante("📅 Période d'analyse", "exp_periode"):
        intervalle_annees = st.sidebar.slider(
            "Intervalle d'années :", 
            min_value=min_annee, 
            max_value=max_annee, 
            value=default_periode, 
            step=1,
            key="slider_periode"
        )
        annee_debut, annee_fin = intervalle_annees

        if [annee_debut, annee_fin] != config.get("periode_analyse"):
            config["periode_analyse"] = [annee_debut, annee_fin]
            save_config(config)

        liste_annees_filtrees = sorted([a for a in df[col_annee].unique() if annee_debut <= a <= annee_fin], reverse=True)
        options_selectbox = [str(a) for a in liste_annees_filtrees] or [str(a) for a in sorted(df[col_annee].unique(), reverse=True)]
        annee_selectionnee = st.sidebar.selectbox("Exercice cible (Comparatifs) :", options=options_selectbox, index=0 if options_selectbox else None)
    else:
        annee_debut, annee_fin = default_periode
        liste_annees_filtrees = sorted([a for a in df[col_annee].unique() if annee_debut <= a <= annee_fin], reverse=True)
        annee_selectionnee = str(liste_annees_filtrees[0]) if liste_annees_filtrees else str(max_annee)

##########################################################################################
# BLOC 7 : SÉLECTION DES INDICATEURS, CARTES KPI ET CRÉATION DES ONGLETS
##########################################################################################

    exclusions = [col_annee, col_etab, "uai_identifiant", "code_de_la_commune", "code_de_l_academie", "code_de_la_region", "rce", "vague", "commune", "academie", "region", "etablissement_id_paysage", "source"]
    colonnes_numeriques = df.select_dtypes(include=['number']).columns.tolist()
    indicateurs_presents = [c for c in colonnes_numeriques if c not in exclusions]
    labels_propres = {c: ' '.join([w.capitalize() for w in c.split('_')]) for c in indicateurs_presents}

    if indicateurs_presents:
        inds_stockes = config.get("indicateurs_choisis", [])
        valeurs_par_defaut = [ind for ind in inds_stockes if ind in indicateurs_presents]
        if not valeurs_par_defaut and "indicateurs_choisis" not in config:
            indicateur_par_defaut = "resultat_net_comptable"
            valeurs_par_defaut = [indicateur_par_defaut] if indicateur_par_defaut in indicateurs_presents else [indicateurs_presents[0]]
        
        indicateurs_choisis = st.multiselect(
            "📉📈 Sélectionnez UN ou DEUX indicateurs financiers à croiser :", 
            options=indicateurs_presents, 
            default=valeurs_par_defaut, 
            format_func=lambda x: labels_propres[x],
            key="multiselect_indicateurs"
        )
        
        if indicateurs_choisis != config.get("indicateurs_choisis"):
            config["indicateurs_choisis"] = indicateurs_choisis
            save_config(config)
        
        if not indicateurs_choisis:
            st.warning("⚠️ Veuillez sélectionner au moins un indicateur financier pour afficher les graphiques.")
        elif len(indicateurs_choisis) > 2:
            st.error("❌ Limitez votre sélection à deux indicateurs maximum.")
        else:
            if annee_selectionnee:
                annee_int = int(annee_selectionnee)

                # Fonction commune pour calculer la valeur globale pondérée sur le même périmètre
                def calculer_valeur_kpi(df_sub, ind_code, est_ratio_jour):
                    if df_sub.empty:
                        return None
                    ind_low = ind_code.lower()
                    
                    if "dizambourg" in ind_low or ("charges_de_personnel" in ind_low and "produits" in ind_low):
                        c_pers = "charges_de_personnel"
                        c_prod = "produits_de_fonctionnement_encaissables"
                        if c_pers in df_sub.columns and c_prod in df_sub.columns:
                            d_val = df_sub.dropna(subset=[c_pers, c_prod]).copy()
                            d_val[c_prod] = pd.to_numeric(d_val[c_prod], errors='coerce')
                            d_val[c_pers] = pd.to_numeric(d_val[c_pers], errors='coerce')
                            d_val = d_val[d_val[c_prod] > 0]
                            if not d_val.empty:
                                return (d_val[c_pers].abs().sum() / d_val[c_prod].sum()) * 100
                                
                    elif "jour" in ind_low:
                        c_num = "tresorerie" if "tresorerie" in ind_low else "fonds_de_roulement_net_global"
                        c_den = "charges_de_fonctionnement_decaissables"
                        if c_num in df_sub.columns and c_den in df_sub.columns:
                            cols_req = [c_den, c_num]
                            # Périmètre commun strict si les deux colonnes existent dans le dataset
                            if "tresorerie" in df_sub.columns and "fonds_de_roulement_net_global" in df_sub.columns:
                                cols_req = [c_den, "tresorerie", "fonds_de_roulement_net_global"]
                            d_val = df_sub.dropna(subset=cols_req).copy()
                            for c in cols_req:
                                d_val[c] = pd.to_numeric(d_val[c], errors='coerce')
                            d_val = d_val.dropna(subset=cols_req)
                            d_val = d_val[d_val[c_den] != 0]
                            if not d_val.empty:
                                return (d_val[c_num].sum() / d_val[c_den].abs().sum()) * 360
                                
                    if df_sub[ind_code].notna().any():
                        return df_sub[ind_code].mean() if est_ratio_jour else df_sub[ind_code].sum()
                    return None

                df_kpi_annee = df[(df[col_annee] == annee_int) & (df[col_etab].isin(etabs_selectionnes))].copy()
                df_kpi_prec = df[(df[col_annee] == annee_int - 1) & (df[col_etab].isin(etabs_selectionnes))].copy()

                # Boucle sur 1 ou 2 indicateurs sélectionnés
                for idx_kpi, ind_courant in enumerate(indicateurs_choisis):
                    label_courant = labels_propres[ind_courant]
                    est_ratio_ou_jour = any(m in ind_courant.lower() for m in ["jour", "dizambourg", "ratio", "taux", "part"])
                    unite_kpi = "%" if ("dizambourg" in ind_courant.lower() or "taux" in ind_courant.lower()) else ("j" if "jour" in ind_courant.lower() else "")

                    df_kpi_annee[ind_courant] = pd.to_numeric(df_kpi_annee[ind_courant], errors='coerce')
                    df_kpi_prec[ind_courant] = pd.to_numeric(df_kpi_prec[ind_courant], errors='coerce')

                    kpi_col1, kpi_col2, kpi_col3, kpi_col4 = st.columns(4)

                    with kpi_col1:
                        if idx_kpi == 0:
                            st.metric(
                                label="🏫 Établissements sélectionnés",
                                value=f"{len(etabs_selectionnes)}",
                                delta=f"Période {annee_debut}–{annee_fin}",
                                delta_color="off"
                            )

                    with kpi_col2:
                        val_act = calculer_valeur_kpi(df_kpi_annee, ind_courant, est_ratio_ou_jour)
                        prefixe = "Global pondéré" if est_ratio_ou_jour else "Cumul sélection"
                        titre_kpi2 = f"📊 {label_courant} — {prefixe} ({annee_int})"
                        if val_act is not None:
                            delta_str = None
                            val_prec = calculer_valeur_kpi(df_kpi_prec, ind_courant, est_ratio_ou_jour)
                            if val_prec is not None:
                                diff = val_act - val_prec
                                delta_str = f"{'+' if diff >= 0 else ''}{formater_abrege(diff, unite_kpi)} vs {annee_int - 1}"
                            st.metric(
                                label=titre_kpi2,
                                value=formater_abrege(val_act, unite_kpi),
                                delta=delta_str
                            )
                        else:
                            st.metric(label=titre_kpi2, value="—")

                    with kpi_col3:
                        titre_kpi3 = f"⚖️ {label_courant} — Médiane ({annee_int})"
                        if not df_kpi_annee.empty and df_kpi_annee[ind_courant].notna().any():
                            med_val = df_kpi_annee[ind_courant].median()
                            st.metric(
                                label=titre_kpi3,
                                value=formater_abrege(med_val, unite_kpi)
                            )
                        else:
                            st.metric(label=titre_kpi3, value="—")

                    with kpi_col4:
                        if etab_surbrillance != "Aucune":
                            titre_kpi4 = f"🎯 {label_courant} — {etab_surbrillance}"
                            df_etab_focus = df[(df[col_annee] == annee_int) & (df[col_etab] == etab_surbrillance)]
                            if not df_etab_focus.empty and pd.notna(df_etab_focus[ind_courant].iloc[0]):
                                val_focus = float(df_etab_focus[ind_courant].iloc[0])
                                st.metric(
                                    label=titre_kpi4,
                                    value=formater_abrege(val_focus, unite_kpi)
                                )
                            else:
                                st.metric(label=titre_kpi4, value="N/D")
                        elif idx_kpi == 0:
                            st.metric(label="🎯 Focus établissement", value="Aucun", delta="Sélectionnable à gauche", delta_color="off")

            st.write("")

            tab_evol, tab_comp, tab_data = st.tabs([
                f"⏱️ Évolution historique ({annee_debut} - {annee_fin})",
                f"🏛️ Analyses comparatives ({annee_selectionnee})",
                "📋 Données détaillées & Export"
            ])

##########################################################################################
# BLOC 8 : ONGLET 1 — ÉVOLUTION HISTORIQUE MULTILATÉRALE (COURBES)
##########################################################################################

            with tab_evol:
                if etabs_selectionnes:
                    col_titre_ev, col_opt_ev = st.columns([4, 1])
                    with col_titre_ev:
                        st.subheader("📈 Trajectoires par établissement")
                    with col_opt_ev:
                        with st.popover("📐 Échelle axe Y", use_container_width=True):
                            activer_echelle_perso = st.checkbox("Personnaliser l'axe Y", value=False, key="cb_echelle_evt")
                            y_min_val, y_max_val = None, None
                            if activer_echelle_perso:
                                df_ech_evt = df[
                                    (df[col_etab].isin(etabs_selectionnes)) & 
                                    (df[col_annee] >= annee_debut) & 
                                    (df[col_annee] <= annee_fin)
                                ]
                                vals_evt = df_ech_evt[indicateurs_choisis].values.flatten()
                                vals_evt = vals_evt[~pd.isna(vals_evt)]
                                if len(vals_evt) > 0:
                                    def_min_evt = float(vals_evt.min())
                                    def_max_evt = float(vals_evt.max())
                                    pas_evt = (def_max_evt - def_min_evt) / 20 if def_max_evt != def_min_evt else 100.0
                                    y_min_val = st.number_input("Min axe Y :", value=def_min_evt, step=pas_evt, key="num_min_evt")
                                    y_max_val = st.number_input("Max axe Y :", value=def_max_evt, step=pas_evt, key="num_max_evt")

                    df_evt = df[
                        (df[col_etab].isin(etabs_selectionnes)) & 
                        (df[col_annee] >= annee_debut) & 
                        (df[col_annee] <= annee_fin)
                    ].sort_values(by=[col_etab, col_annee]).copy()
                    df_evt[col_annee] = df_evt[col_annee].astype(str)

                    indicateurs_affiches_evt = []
                    if len(indicateurs_choisis) == 2:
                        cols_cb_ev = st.columns([1.2, 1.2, 3])
                        for i_cb, ind in enumerate(indicateurs_choisis):
                            with cols_cb_ev[i_cb]:
                                if st.checkbox(f"👁️ {labels_propres[ind]}", value=True, key=f"cb_vis_evt_{ind}"):
                                    indicateurs_affiches_evt.append(ind)
                                    
                    else:
                        indicateurs_affiches_evt = list(indicateurs_choisis)

                    if not indicateurs_affiches_evt:
                        st.info("💡 Cochez au moins un indicateur ci-dessus pour afficher les courbes.")
                    else:
                        activer_double_axe_evt = False
                        ind_axe_sec = None

                        if len(indicateurs_affiches_evt) == 2:
                            ind1, ind2 = indicateurs_affiches_evt[0], indicateurs_affiches_evt[1]
                            max1 = pd.to_numeric(df_evt[ind1], errors='coerce').abs().max()
                            max2 = pd.to_numeric(df_evt[ind2], errors='coerce').abs().max()

                            est_unitaire_1 = any(m in ind1.lower() for m in ["jour", "dizambourg", "ratio", "taux", "part"])
                            est_unitaire_2 = any(m in ind2.lower() for m in ["jour", "dizambourg", "ratio", "taux", "part"])

                            ecart_echelle = (
                                pd.notna(max1) and pd.notna(max2) 
                                and min(max1, max2) > 0 
                                and (max(max1, max2) / min(max1, max2) > 100)
                            )

                            if (est_unitaire_1 != est_unitaire_2) or ecart_echelle:
                                activer_double_axe_evt = True
                                if est_unitaire_1 != est_unitaire_2:
                                    ind_axe_sec = ind2 if est_unitaire_2 else ind1
                                else:
                                    ind_axe_sec = ind2 if max2 < max1 else ind1

                        fig_line = make_subplots(specs=[[{"secondary_y": activer_double_axe_evt}]])
                        palette_couleurs = px.colors.qualitative.Plotly

                        if len(etabs_selectionnes) == 1:
                            etab_unique = etabs_selectionnes[0]
                            for idx_ind, ind in enumerate(indicateurs_affiches_evt):
                                est_sec = activer_double_axe_evt and (ind == ind_axe_sec)
                                couleur = "#E63946" if etab_surbrillance != "Aucune" else palette_couleurs[idx_ind % len(palette_couleurs)]
                                largeur = 6 if etab_surbrillance != "Aucune" else 2.5
                                taille_point = 10 if etab_surbrillance != "Aucune" else 6

                                fig_line.add_trace(
                                    go.Scatter(
                                        x=df_evt[col_annee],
                                        y=df_evt[ind],
                                        mode="lines+markers",
                                        name=labels_propres[ind],
                                        line=dict(color=couleur, width=largeur, dash="dash" if idx_ind == 1 else "solid"),
                                        marker=dict(color=couleur, size=taille_point)
                                    ),
                                    secondary_y=est_sec
                                )
                            titre_line = f"Suivi annuel pour {etab_unique}"
                        else:
                            etabs_ordonnes = sorted(df_evt[col_etab].unique())
                            for idx_etab, etab in enumerate(etabs_ordonnes):
                                df_sub_etab = df_evt[df_evt[col_etab] == etab]
                                est_surbrillance = (etab_surbrillance != "Aucune") and (etab == etab_surbrillance)
                                couleur_base = "#E63946" if est_surbrillance else palette_couleurs[idx_etab % len(palette_couleurs)]
                                largeur = 6 if est_surbrillance else (1.5 if etab_surbrillance != "Aucune" else 2)
                                opacite = 1.0 if (est_surbrillance or etab_surbrillance == "Aucune") else 0.45
                                taille_point = 10 if est_surbrillance else 6

                                for idx_ind, ind in enumerate(indicateurs_affiches_evt):
                                    est_sec = activer_double_axe_evt and (ind == ind_axe_sec)
                                    nom_trace = f"{etab} — {labels_propres[ind]}" if len(indicateurs_affiches_evt) == 2 else etab

                                    fig_line.add_trace(
                                        go.Scatter(
                                            x=df_sub_etab[col_annee],
                                            y=df_sub_etab[ind],
                                            mode="lines+markers",
                                            name=nom_trace,
                                            opacity=opacite,
                                            line=dict(
                                                color=couleur_base,
                                                width=largeur,
                                                dash="dash" if idx_ind == 1 else "solid"
                                            ),
                                            marker=dict(color=couleur_base, size=taille_point)
                                        ),
                                        secondary_y=est_sec
                                    )
                            titre_line = "Comparatif historique croisé"

                        fig_line.update_traces(
                            hovertemplate=(
                                "<b>%{fullData.name}</b><br>"
                                "Exercice : %{x}<br>"
                                "Valeur : <b>%{y:,.2f}</b>"
                                "<extra></extra>"
                            )
                        )
                        fig_line.update_layout(
                            title=titre_line,
                            xaxis=dict(title="Exercice", type="category"),
                            hovermode="closest",
                            height=460
                        )

                        if activer_double_axe_evt:
                            ind_pri = [i for i in indicateurs_affiches_evt if i != ind_axe_sec][0]
                            fig_line.update_yaxes(title_text=f"{labels_propres[ind_pri]} (Axe gauche)", secondary_y=False)
                            fig_line.update_yaxes(title_text=f"{labels_propres[ind_axe_sec]} (Axe droit — pointillés)", secondary_y=True, showgrid=False)
                        else:
                            titre_y = labels_propres[indicateurs_affiches_evt[0]] if len(indicateurs_affiches_evt) == 1 else "Montant / Valeur"
                            fig_line.update_yaxes(title_text=titre_y, secondary_y=False)

                        if activer_echelle_perso and y_min_val is not None and y_max_val is not None:
                            fig_line.update_yaxes(range=[y_min_val, y_max_val], secondary_y=False)

                        st.plotly_chart(fig_line, use_container_width=True)

##########################################################################################
# BLOC 9 : ONGLET 1 — CALCUL DE L'ÉVOLUTION AGRÉGÉE
##########################################################################################

                    st.divider()

                    col_titre_agg, col_opt_agg = st.columns([4, 1])
                    with col_titre_agg:
                        st.subheader("📊 Évolution agrégée de la sélection")
                    with col_opt_agg:
                        afficher_valeurs_agg = st.checkbox(
                            "Afficher valeurs",
                            value=config.get("afficher_valeurs", False),
                            key="cb_afficher_valeurs_agg"
                        )

                    indicateurs_affiches_agg = []
                    if len(indicateurs_choisis) == 2:
                        cols_cb_agg = st.columns([1.2, 1.2, 3])
                        for i_cb, ind in enumerate(indicateurs_choisis):
                            with cols_cb_agg[i_cb]:
                                if st.checkbox(f"👁️ {labels_propres[ind]}", value=True, key=f"cb_vis_agg_{ind}"):
                                    indicateurs_affiches_agg.append(ind)
                    else:
                        indicateurs_affiches_agg = list(indicateurs_choisis)

                    col_charges_pers = next((c for c in df.columns if labels_propres.get(c) == "Charges De Personnel" or c == "charges_de_personnel"), None)
                    col_prod_enc = next((c for c in df.columns if labels_propres.get(c) == "Produits De Fonctionnement Encaissables" or c == "produits_de_fonctionnement_encaissables"), None)
                    col_tresorerie = next((c for c in df.columns if labels_propres.get(c) == "Tresorerie" or c == "tresorerie"), None)
                    col_charges_dec = next((c for c in df.columns if labels_propres.get(c) == "Charges De Fonctionnement Decaissables" or c == "charges_de_fonctionnement_decaissables"), None)
                    col_fdr = next((c for c in df.columns if labels_propres.get(c) == "Fonds De Roulement Net Global" or c == "fonds_de_roulement_net_global"), None)

                    liste_dfs_agg = []
                    df_agg_export = pd.DataFrame()

                    if not indicateurs_affiches_agg:
                        st.info("💡 Cochez au moins un indicateur ci-dessus pour afficher les barres.")
                    else:
                        for ind in indicateurs_affiches_agg:
                            df_evt[ind] = pd.to_numeric(df_evt[ind], errors='coerce')
                            ind_lower = ind.lower()

                            if "dizambourg" in ind_lower or ("charges_de_personnel" in ind_lower and "produits" in ind_lower):
                                if col_charges_pers and col_prod_enc:
                                    df_evt[col_charges_pers] = pd.to_numeric(df_evt[col_charges_pers], errors='coerce')
                                    df_evt[col_prod_enc] = pd.to_numeric(df_evt[col_prod_enc], errors='coerce')
                                    df_valide = df_evt.dropna(subset=[col_charges_pers, col_prod_enc]).copy()
                                    df_valide = df_valide[df_valide[col_prod_enc] > 0]
                                    df_temp = df_valide.groupby(col_annee, as_index=False)[[col_charges_pers, col_prod_enc]].sum()
                                    df_temp["Valeur_Agregee"] = (df_temp[col_charges_pers].abs() / df_temp[col_prod_enc]) * 100
                                    label_ind = f"{labels_propres[ind]} (Ratio global %)"
                                    df_temp["Texte_Valeur"] = df_temp["Valeur_Agregee"].apply(lambda x: formater_abrege(x, unite="%"))
                                    df_temp["Detail_Popup"] = df_temp.apply(
                                        lambda r: f"Total Charges de personnel : {formater_abrege(abs(r[col_charges_pers]))} €<br>Total Produits encaissables : {formater_abrege(r[col_prod_enc])} €",
                                        axis=1
                                    )
                                else:
                                    st.error("⚠️ Colonnes manquantes pour Dizambourg.")
                                    continue

                            elif "jour" in ind_lower:
                                est_treso = "tresorerie" in ind_lower
                                col_numerateur = col_tresorerie if est_treso else col_fdr
                                nom_numerateur = "Trésorerie" if est_treso else "Fonds de roulement net global"

                                if col_numerateur and col_charges_dec:
                                    df_evt[col_numerateur] = pd.to_numeric(df_evt[col_numerateur], errors='coerce')
                                    df_evt[col_charges_dec] = pd.to_numeric(df_evt[col_charges_dec], errors='coerce')
                                    
                                    # Périmètre commun : établissements ayant les charges décaissables ET les deux numérateurs renseignés (si disponibles)
                                    cols_requises = [col_charges_dec, col_numerateur]
                                    if col_tresorerie and col_fdr:
                                        df_evt[col_tresorerie] = pd.to_numeric(df_evt[col_tresorerie], errors='coerce')
                                        df_evt[col_fdr] = pd.to_numeric(df_evt[col_fdr], errors='coerce')
                                        cols_requises = [col_charges_dec, col_tresorerie, col_fdr]

                                    df_valide = df_evt.dropna(subset=cols_requises).copy()
                                    df_valide = df_valide[df_valide[col_charges_dec] != 0]
                                    
                                    df_temp = df_valide.groupby(col_annee, as_index=False).agg(
                                        **{
                                            col_numerateur: (col_numerateur, "sum"),
                                            col_charges_dec: (col_charges_dec, "sum"),
                                            "nb_etabs_calc": (col_etab, "nunique")
                                        }
                                    )
                                    df_temp["Valeur_Agregee"] = (df_temp[col_numerateur] / df_temp[col_charges_dec].abs()) * 360
                                    label_ind = f"{labels_propres[ind]} (Global 360j)"
                                    df_temp["Texte_Valeur"] = df_temp["Valeur_Agregee"].apply(lambda x: formater_abrege(x, unite="j"))
                                    df_temp["Detail_Popup"] = df_temp.apply(
                                        lambda r: (
                                            f"<b>Détail du calcul ({int(r['nb_etabs_calc'])} étab. — base 360 j) :</b><br>"
                                            f"• Total {nom_numerateur} : {formater_abrege(r[col_numerateur])} €<br>"
                                            f"• Total Charges décaissables : {formater_abrege(abs(r[col_charges_dec]))} €<br>"
                                            f"• Charge quotidienne (÷ 360) : {formater_abrege(abs(r[col_charges_dec]) / 360)} € / j<br>"
                                            f"• Formule : ({formater_abrege(r[col_numerateur])} ÷ {formater_abrege(abs(r[col_charges_dec]))}) × 360 = <b>{formater_abrege(r['Valeur_Agregee'], unite='j')}</b>"
                                        ),
                                        axis=1
                                    )
                                else:
                                    st.error(f"⚠️ Colonnes manquantes pour {labels_propres[ind]}.")
                                    continue
                            else:
                                df_temp = df_evt.groupby(col_annee, as_index=False)[ind].sum()
                                df_temp = df_temp.rename(columns={ind: "Valeur_Agregee"})
                                label_ind = f"{labels_propres[ind]} (Somme)"
                                df_temp["Texte_Valeur"] = df_temp["Valeur_Agregee"].apply(formater_abrege)
                                df_temp["Detail_Popup"] = "Somme directe de la sélection"

                            df_temp["Indicateur"] = label_ind
                            liste_dfs_agg.append(df_temp[[col_annee, "Valeur_Agregee", "Texte_Valeur", "Indicateur", "Detail_Popup"]])

##########################################################################################
# BLOC 10 : ONGLET 1 — GRAPHIQUE EN BARRES DE L'ÉVOLUTION AGRÉGÉE
##########################################################################################

                    if liste_dfs_agg:
                        df_agg_final = pd.concat(liste_dfs_agg, ignore_index=True)
                        df_agg_export = df_agg_final.pivot(
                            index=col_annee, 
                            columns="Indicateur", 
                            values="Valeur_Agregee"
                        ).reset_index()

                        indicateurs_uniques = df_agg_final["Indicateur"].unique().tolist()
                        types_unitaire = [
                            any(mot in ind_nom for mot in ["Moyenne", "Ratio global", "Global"]) 
                            for ind_nom in indicateurs_uniques
                        ]
                        max_par_ind = [
                            df_agg_final[df_agg_final["Indicateur"] == nom]["Valeur_Agregee"].abs().max()
                            for nom in indicateurs_uniques
                        ]
                        ecart_echelle = (
                            len(max_par_ind) == 2 
                            and min(max_par_ind) > 0 
                            and (max(max_par_ind) / min(max_par_ind) > 100)
                        )
                        activer_double_axe = (len(indicateurs_uniques) == 2) and (
                            (len(set(types_unitaire)) == 2) or ecart_echelle
                        )

                        fig_bar_agg = make_subplots(specs=[[{"secondary_y": activer_double_axe}]])
                        couleurs_streamlit = ["#0068c9", "#83c9ff", "#ff2b2b", "#ffabab", "#29b09d"]

                        for idx, ind_nom in enumerate(indicateurs_uniques):
                            df_sub = df_agg_final[df_agg_final["Indicateur"] == ind_nom]
                            est_axe_secondaire = activer_double_axe and (idx == max_par_ind.index(min(max_par_ind)))
                            idx_couleur = next(
                                (i for i, ind_code in enumerate(indicateurs_choisis) if ind_nom.startswith(labels_propres[ind_code])),
                                idx
                            )

                            fig_bar_agg.add_trace(
                                go.Bar(
                                    x=df_sub[col_annee],
                                    y=df_sub["Valeur_Agregee"],
                                    name=ind_nom,
                                    offsetgroup=str(idx),
                                    marker_color=couleurs_streamlit[idx_couleur % len(couleurs_streamlit)],
                                    text=df_sub["Texte_Valeur"] if afficher_valeurs_agg else None,
                                    textposition="outside" if afficher_valeurs_agg else None,
                                    cliponaxis=False,
                                    textfont=dict(size=11),
                                    customdata=df_sub[["Texte_Valeur", "Detail_Popup"]].values,
                                    hovertemplate=(
                                        f"<b>{ind_nom}</b><br>"
                                        "Exercice : %{x}<br>"
                                        "Valeur calculée : <b>%{customdata[0]}</b><br>"
                                        "<br>%{customdata[1]}"
                                        "<extra></extra>"
                                    )
                                ),
                                secondary_y=est_axe_secondaire
                            )

                        fig_bar_agg.update_layout(
                            title="Agrégat global de la sélection",
                            barmode="group",
                            xaxis=dict(title="Exercice", type="category"),
                            legend=dict(title="Indicateur"),
                            margin=dict(t=70) if afficher_valeurs_agg else dict(t=50),
                            height=420
                        )

                        if activer_double_axe:
                            fig_bar_agg.update_yaxes(title_text="Somme (€)", secondary_y=False)
                            fig_bar_agg.update_yaxes(title_text="Jours / Ratio (%)", secondary_y=True, showgrid=False)
                        else:
                            titre_axe_unique = indicateurs_uniques[0] if len(indicateurs_uniques) == 1 else "Montant / Valeur"
                            fig_bar_agg.update_yaxes(title_text=titre_axe_unique, secondary_y=False)

                        st.plotly_chart(fig_bar_agg, use_container_width=True)
                else:
                    df_agg_export = pd.DataFrame()
                    st.info("💡 Sélectionnez des établissements dans la barre latérale pour afficher les graphiques.")


##########################################################################################
# BLOC 11 : ONGLET 2 — OPTIONS POPOVER ET PRÉPARATION DES COMPARATIFS ANNUELS
##########################################################################################

            with tab_comp:
                if annee_selectionnee:
                    col_head_comp, col_pop_comp = st.columns([4, 1])
                    with col_head_comp:
                        st.subheader(f"Classements et positionnement — Exercice {annee_selectionnee}")
                    with col_pop_comp:
                        with st.popover("⚙️ Options graphiques", use_container_width=True):
                            orientation_choix = st.radio(
                                "Orientation des barres :",
                                options=["Horizontale", "Verticale"],
                                index=0 if config.get("orientation_barres", "Horizontale") == "Horizontale" else 1,
                                horizontal=True,
                                key="radio_orientation"
                            )
                            if orientation_choix != config.get("orientation_barres"):
                                config["orientation_barres"] = orientation_choix
                                save_config(config)

                            afficher_valeurs = st.checkbox(
                                "Afficher les valeurs sur les barres",
                                value=config.get("afficher_valeurs", False),
                                key="cb_afficher_valeurs"
                            )
                            if afficher_valeurs != config.get("afficher_valeurs"):
                                config["afficher_valeurs"] = afficher_valeurs
                                save_config(config)

                            nb_top = st.slider(
                                "Taille du Top National :", 
                                min_value=5, 
                                max_value=100, 
                                value=config.get("nb_top", 15), 
                                step=5,
                                key="slider_nb_top"
                            )
                            if nb_top != config.get("nb_top"):
                                config["nb_top"] = nb_top
                                save_config(config)

                            top_univ_seulement = st.checkbox(
                                "Ne comparer qu'aux universités", 
                                value=config.get("top_univ_seulement", True),
                                key="cb_top_univ"
                            )
                            if top_univ_seulement != config.get("top_univ_seulement"):
                                config["top_univ_seulement"] = top_univ_seulement
                                save_config(config)

                            st.divider()
                            activer_echelle_sel = st.checkbox("Échelle manuelle (Sélection)", value=False, key="cb_echelle_sel")
                            activer_echelle_glob = st.checkbox("Échelle manuelle (Top National)", value=False, key="cb_echelle_glob")

                    est_horizontal = (orientation_choix == "Horizontale")
                    df_annee_base = df[df[col_annee] == int(annee_selectionnee)].copy()
                    for ind in indicateurs_choisis:
                        df_annee_base[ind] = pd.to_numeric(df_annee_base[ind], errors='coerce')

                    df_sel_melted = pd.DataFrame()
                    if etabs_selectionnes:
                        df_selection_clean = df_annee_base[df_annee_base[col_etab].isin(etabs_selectionnes)].copy()
                        premier_ind = indicateurs_choisis[0]
                        df_selection_clean = (
                            df_selection_clean.groupby(col_etab, as_index=False)[indicateurs_choisis]
                            .mean()
                            .sort_values(
                                by=premier_ind, 
                                ascending=est_horizontal, 
                                na_position="first" if est_horizontal else "last"
                            )
                        )
                        df_sel_melted = df_selection_clean.melt(
                            id_vars=[col_etab], 
                            value_vars=indicateurs_choisis, 
                            var_name="Indicateur", 
                            value_name="Montant"
                        ).dropna()
                        df_sel_melted["Indicateur"] = df_sel_melted["Indicateur"].map(labels_propres)

                    df_glob_melted = pd.DataFrame()
                    df_annee_base_clean = df_annee_base.dropna(subset=indicateurs_choisis).copy()
                    if top_univ_seulement:
                        etabs_config = set()
                        for cat in ["alliances", "groupes", "typologies"]:
                            for sous_liste in config.get(cat, {}).values():
                                etabs_config.update(sous_liste)
                        df_global_clean = df_annee_base_clean[df_annee_base_clean[col_etab].isin(etabs_config)]
                    else:
                        df_global_clean = df_annee_base_clean

                    if not df_global_clean.empty:
                        premier_ind = indicateurs_choisis[0]
                        top_df = (
                            df_global_clean.groupby(col_etab, as_index=False)[indicateurs_choisis]
                            .mean()
                            .sort_values(by=premier_ind, ascending=False)
                            .head(nb_top)
                            .sort_values(by=premier_ind, ascending=est_horizontal)
                        )
                        df_glob_melted = top_df.melt(
                            id_vars=[col_etab], 
                            value_vars=indicateurs_choisis, 
                            var_name="Indicateur", 
                            value_name="Montant"
                        ).dropna()
                        df_glob_melted["Indicateur"] = df_glob_melted["Indicateur"].map(labels_propres)

                    sel_min_val, sel_max_val = None, None
                    glob_min_val, glob_max_val = None, None
                    if activer_echelle_sel or activer_echelle_glob:
                        col_b1, col_b2, col_b3, col_b4 = st.columns(4)
                        if activer_echelle_sel and not df_sel_melted.empty:
                            def_min_sel = float(df_sel_melted["Montant"].min())
                            def_max_sel = float(df_sel_melted["Montant"].max())
                            pas_sel = (def_max_sel - def_min_sel) / 20 if def_max_sel != def_min_sel else 100.0
                            with col_b1:
                                sel_min_val = st.number_input("Min (Sélection) :", value=def_min_sel, step=pas_sel, key="num_min_sel")
                            with col_b2:
                                sel_max_val = st.number_input("Max (Sélection) :", value=def_max_sel, step=pas_sel, key="num_max_sel")
                        if activer_echelle_glob and not df_glob_melted.empty:
                            def_min_glob = float(df_glob_melted["Montant"].min())
                            def_max_glob = float(df_glob_melted["Montant"].max())
                            pas_glob = (def_max_glob - def_min_glob) / 20 if def_max_glob != def_min_glob else 100.0
                            with col_b3:
                                glob_min_val = st.number_input("Min (Top National) :", value=def_min_glob, step=pas_glob, key="num_min_glob")
                            with col_b4:
                                glob_max_val = st.number_input("Max (Top National) :", value=def_max_glob, step=pas_glob, key="num_max_glob")

##########################################################################################
# BLOC 12 : ONGLET 2 — GRAPHIQUE ZOOM SUR VOTRE SÉLECTION
##########################################################################################

                    couleurs_streamlit = ["#0068c9", "#83c9ff", "#ff2b2b", "#ffabab", "#29b09d"]
                    map_couleurs_comparatifs = {
                        labels_propres[ind]: couleurs_streamlit[i % len(couleurs_streamlit)]
                        for i, ind in enumerate(indicateurs_choisis)
                    }

                    nb_lignes_max = max(len(etabs_selectionnes), nb_top)
                    hauteur_commune_h = min(850, max(450, 300 + (nb_lignes_max * 24)))

                    if est_horizontal:
                        graphe_col1, graphe_col2 = st.columns(2, gap="medium")
                    else:
                        graphe_col1 = st.container()
                        graphe_col2 = st.container()

                    with graphe_col1:
                        st.markdown("### 🎯 Zoom sur votre sélection")
                        if etabs_selectionnes:
                            inds_visibles_sel = []
                            if len(indicateurs_choisis) == 2:
                                c_s1, c_s2, _ = st.columns([1.2, 1.2, 3])
                                for i_s, ind in enumerate(indicateurs_choisis):
                                    with (c_s1 if i_s == 0 else c_s2):
                                        if st.checkbox(labels_propres[ind], value=True, key=f"cb_vis_sel_{ind}"):
                                            inds_visibles_sel.append(labels_propres[ind])
                            else:
                                inds_visibles_sel = [labels_propres[i] for i in indicateurs_choisis]

                            if not inds_visibles_sel:
                                st.info("💡 Cochez au moins un indicateur ci-dessus.")
                            elif not df_sel_melted.empty:
                                df_sel_affiche = df_sel_melted[df_sel_melted["Indicateur"].isin(inds_visibles_sel)].copy()
                                df_sel_affiche["Texte_Valeur"] = df_sel_affiche["Montant"].apply(formater_abrege)

                                ind_tri_sel = inds_visibles_sel[0]
                                ordre_etabs_dyn = (
                                    df_sel_affiche[df_sel_affiche["Indicateur"] == ind_tri_sel]
                                    .sort_values(by="Montant", ascending=est_horizontal)[col_etab]
                                    .tolist()
                                )

                                fig_bar_sel = px.bar(
                                    df_sel_affiche, 
                                    x="Montant" if est_horizontal else col_etab, 
                                    y=col_etab if est_horizontal else "Montant", 
                                    color="Indicateur", 
                                    color_discrete_map=map_couleurs_comparatifs,
                                    barmode="group", 
                                    orientation='h' if est_horizontal else 'v', 
                                    title="Structure interne du groupe",
                                    text="Texte_Valeur" if afficher_valeurs else None
                                )
                                
                                if afficher_valeurs:
                                    fig_bar_sel.update_traces(
                                        textposition="outside", 
                                        cliponaxis=False,
                                        constraintext="none",
                                        textfont=dict(size=11)
                                    )
                                
                                if est_horizontal:
                                    fig_bar_sel.update_yaxes(categoryorder="array", categoryarray=ordre_etabs_dyn)
                                    fig_bar_sel.update_layout(
                                        height=hauteur_commune_h,
                                        margin=dict(r=75) if afficher_valeurs else dict(r=20)
                                    )
                                    if activer_echelle_sel and sel_min_val is not None and sel_max_val is not None:
                                        fig_bar_sel.update_xaxes(range=[sel_min_val, sel_max_val])
                                else:
                                    fig_bar_sel.update_xaxes(categoryorder="array", categoryarray=ordre_etabs_dyn, tickangle=-45)
                                    fig_bar_sel.update_layout(
                                        height=520,
                                        margin=dict(t=70) if afficher_valeurs else dict(t=50)
                                    )
                                    if activer_echelle_sel and sel_min_val is not None and sel_max_val is not None:
                                        fig_bar_sel.update_yaxes(range=[sel_min_val, sel_max_val])
                                
                                if etab_surbrillance != "Aucune" and etab_surbrillance in df_sel_affiche[col_etab].values:
                                    for trace in fig_bar_sel.data:
                                        coords_etab = trace.y if est_horizontal else trace.x
                                        colors = ["#E63946" if val == etab_surbrillance else trace.marker.color for val in coords_etab]
                                        trace.marker.color = colors

                                st.plotly_chart(fig_bar_sel, use_container_width=True)
                            else: 
                                st.warning("Aucune donnée disponible.")
                        else: 
                            st.info("💡 Sélectionnez des établissements à gauche.")


##########################################################################################
# BLOC 13 : ONGLET 2 (CONTEXTE NATIONAL) + ONGLET 3 (DONNÉES DÉTAILLÉES & EXPORT)
##########################################################################################

                    with graphe_col2:
                        st.markdown("### 🇫🇷 Contexte national global")
                        if not df_global_clean.empty:
                            inds_visibles_glob = []
                            if len(indicateurs_choisis) == 2:
                                c_g1, c_g2, _ = st.columns([1.2, 1.2, 3])
                                for i_g, ind in enumerate(indicateurs_choisis):
                                    with (c_g1 if i_g == 0 else c_g2):
                                        if st.checkbox(labels_propres[ind], value=True, key=f"cb_vis_glob_{ind}"):
                                            inds_visibles_glob.append(labels_propres[ind])
                            else:
                                inds_visibles_glob = [labels_propres[i] for i in indicateurs_choisis]

                            if not inds_visibles_glob:
                                st.info("💡 Cochez au moins un indicateur ci-dessus.")
                            elif not df_glob_melted.empty:
                                ind_tri_glob_code = next(k for k, v in labels_propres.items() if v == inds_visibles_glob[0])
                                top_df_dyn = (
                                    df_global_clean.groupby(col_etab, as_index=False)[indicateurs_choisis]
                                    .mean()
                                    .sort_values(by=ind_tri_glob_code, ascending=False)
                                    .head(nb_top)
                                    .sort_values(by=ind_tri_glob_code, ascending=est_horizontal)
                                )
                                ordre_etabs_glob_dyn = top_df_dyn[col_etab].tolist()

                                df_glob_affiche = top_df_dyn.melt(
                                    id_vars=[col_etab],
                                    value_vars=[k for k, v in labels_propres.items() if v in inds_visibles_glob],
                                    var_name="Indicateur",
                                    value_name="Montant"
                                ).dropna()
                                df_glob_affiche["Indicateur"] = df_glob_affiche["Indicateur"].map(labels_propres)
                                df_glob_affiche["Texte_Valeur"] = df_glob_affiche["Montant"].apply(formater_abrege)

                                fig_bar_glob = px.bar(
                                    df_glob_affiche, 
                                    x="Montant" if est_horizontal else col_etab, 
                                    y=col_etab if est_horizontal else "Montant", 
                                    color="Indicateur", 
                                    color_discrete_map=map_couleurs_comparatifs,
                                    barmode="group", 
                                    orientation='h' if est_horizontal else 'v', 
                                    title=f"Top {nb_top} National",
                                    text="Texte_Valeur" if afficher_valeurs else None
                                )
                                
                                if afficher_valeurs:
                                    fig_bar_glob.update_traces(
                                        textposition="outside", 
                                        cliponaxis=False,
                                        constraintext="none",
                                        textfont=dict(size=11)
                                    )
                                
                                if est_horizontal:
                                    fig_bar_glob.update_yaxes(categoryorder="array", categoryarray=ordre_etabs_glob_dyn)
                                    fig_bar_glob.update_layout(
                                        height=hauteur_commune_h,
                                        margin=dict(r=75) if afficher_valeurs else dict(r=20)
                                    )
                                    if activer_echelle_glob and glob_min_val is not None and glob_max_val is not None:
                                        fig_bar_glob.update_xaxes(range=[glob_min_val, glob_max_val])
                                else:
                                    fig_bar_glob.update_xaxes(categoryorder="array", categoryarray=ordre_etabs_glob_dyn, tickangle=-45)
                                    fig_bar_glob.update_layout(
                                        height=520,
                                        margin=dict(t=70) if afficher_valeurs else dict(t=50)
                                    )
                                    if activer_echelle_glob and glob_min_val is not None and glob_max_val is not None:
                                        fig_bar_glob.update_yaxes(range=[glob_min_val, glob_max_val])
                                
                                if etab_surbrillance != "Aucune" and etab_surbrillance in df_glob_affiche[col_etab].values:
                                    for trace in fig_bar_glob.data:
                                        coords_etab = trace.y if est_horizontal else trace.x
                                        colors = ["#E63946" if val == etab_surbrillance else trace.marker.color for val in coords_etab]
                                        trace.marker.color = colors
                                        
                                st.plotly_chart(fig_bar_glob, use_container_width=True)
                            else: 
                                st.warning("Aucune donnée disponible.")
                        else: 
                            st.warning("Aucune donnée disponible pour cette année.")
                else: 
                    st.info("💡 Veuillez charger un fichier de données.")

            with tab_data:
                df_table = df[(df[col_annee] >= annee_debut) & (df[col_annee] <= annee_fin)].copy()
                if etabs_selectionnes: 
                    df_table = df_table[df_table[col_etab].isin(etabs_selectionnes)]

                col_info_dl, col_btn_dl = st.columns([3, 1])
                with col_info_dl:
                    st.subheader(f"Table des données filtrées ({len(df_table)} lignes)")
                    st.caption(f"Période : {annee_debut} – {annee_fin} | Établissements : {len(etabs_selectionnes) if etabs_selectionnes else 'Tous'}")
                with col_btn_dl:
                    try:
                        buffer = io.BytesIO()
                        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                            df_table.to_excel(writer, index=False, sheet_name='Données Filtrées')
                            if not df_agg_export.empty:
                                df_agg_export.to_excel(writer, index=False, sheet_name='Évolution Agrégée')
                        buffer.seek(0)
                        st.download_button(
                            label="📥 Exporter en Excel (.xlsx)", 
                            data=buffer, 
                            file_name="indicateurs_financiers_filtres.xlsx", 
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            type="primary",
                            use_container_width=True
                        )
                    except ImportError:
                        csv_data = df_table.to_csv(index=False).encode('utf-8')
                        st.download_button(
                            label="📥 Exporter en CSV",
                            data=csv_data,
                            file_name="indicateurs_financiers_filtres.csv",
                            mime="text/csv",
                            type="primary",
                            use_container_width=True
                        )

                df_affichage = df_table.copy()
                df_affichage[col_annee] = df_affichage[col_annee].astype(str)
                st.dataframe(df_affichage, use_container_width=True, height=550)
    else: 
        st.warning("Aucun indicateur trouvé.")
else: 
    st.error("Le fichier de données est vide ou introuvable.")
