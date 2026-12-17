##########################################################################################
# BLOC 1
##########################################################################################

import streamlit as st
import pandas as pd
import plotly.express as px
import json
import os
import io
from datetime import datetime

st.set_page_config(page_title="Indicateurs Financiers ESR", page_icon="📊", layout="wide")
st.title("🔎 Analyse multi-indicateurs des opérateurs de l'ESR")

FICHIER_JSON = "fr-esr-operateurs-indicateurs-financiers.json"
CONFIG_FILE = "config_etablissements.json"
INIT_CONFIG_FILE = "config_etablissements_init.json"

# --- Fonction utilitaire de formatage abrégé ---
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

# --- Gestion de la configuration persistante ---
def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

def ensure_config_defaults(data):
    if "checkboxes" not in data:
        data["checkboxes"] = {}
    if "nb_top" not in data:
        data["nb_top"] = 15
    if "top_univ_seulement" not in data:
        data["top_univ_seulement"] = True
    if "orientation_barres" not in data:
        data["orientation_barres"] = "Horizontale"
    if "afficher_valeurs" not in data:
        data["afficher_valeurs"] = False
    if "indicateurs_choisis" not in data:
        data["indicateurs_choisis"] = ["resultat_net_comptable"]
    return data

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return ensure_config_defaults(data)
        except Exception as e:
            st.sidebar.error(f"Erreur de lecture de {CONFIG_FILE} : {e}")

    if os.path.exists(INIT_CONFIG_FILE):
        try:
            with open(INIT_CONFIG_FILE, "r", encoding="utf-8") as f:
                init_data = json.load(f)
            init_data = ensure_config_defaults(init_data)
            save_config(init_data)
            return init_data
        except Exception as e:
            st.sidebar.error(f"Erreur de lecture de {INIT_CONFIG_FILE} : {e}")

    fallback = {
        "alliances": {"udice": [], "initiative": [], "auref": [], "anvpca": []},
        "groupes": {"superieur": [], "groupe_1": [], "groupe_2": []},
        "typologies": {"avec_sante": [], "sans_sante": [], "sciences_med": [], "droit_eco": [], "lettres_shs": []},
        "etab_mis_en_evidence": "Aucune",
        "periode_analyse": None,
        "checkboxes": {},
        "nb_top": 15,
        "top_univ_seulement": True,
        "orientation_barres": "Horizontale",
        "afficher_valeurs": False,
        "indicateurs_choisis": ["resultat_net_comptable"]
    }
    save_config(fallback)
    return fallback

config = load_config()

# --- Chargement des données ---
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
    else:
        return pd.DataFrame()

file_mtime = os.path.getmtime(FICHIER_JSON) if os.path.exists(FICHIER_JSON) else 0
df = load_api_json_local(file_mtime).copy()

if os.path.exists(FICHIER_JSON):
    date_Fichier = datetime.fromtimestamp(file_mtime).strftime('%d/%m/%Y à %H:%M')
    st.write(f"📅 **Dernière mise à jour du fichier de données :** {date_Fichier}")
else:
    st.write("📅 **Aucun fichier de données chargé actuellement.**")
    st.info("👋 Bienvenue ! Veuillez glisser le fichier de données dans la barre latérale pour initialiser l'application.")

# --- Barre latérale : Upload ---
st.sidebar.header("🔄 Mise à jour du fichier")
url_ministere = "https://data.enseignementsup-recherche.gouv.fr/api/explore/v2.1/catalog/datasets/fr-esr-operateurs-indicateurs-financiers/exports/json/"
st.sidebar.link_button("🌐 1. Télécharger via le Navigateur", url_ministere)
fichier_uploade = st.sidebar.file_uploader("2. Glissez le fichier JSON reçu ici :", type=["json"])

if fichier_uploade is not None:
    try:
        contenu_json = json.load(fichier_uploade)
        with open(FICHIER_JSON, "w", encoding="utf-8") as f:
            json.dump(contenu_json, f, ensure_ascii=False)
        st.sidebar.success("🎉 Fichier enregistré avec succès !")
        st.cache_data.clear()
        st.rerun()
    except Exception as e:
        st.sidebar.error(f"Fichier JSON invalide : {e}")

st.sidebar.markdown("---")

##########################################################################################
# BLOC 2
##########################################################################################

if not df.empty:
    col_etab = "etablissement_lib"
    col_annee = "exercice"
    df[col_annee] = pd.to_numeric(df[col_annee], errors='coerce')
    df = df.dropna(subset=[col_annee])
    df[col_annee] = df[col_annee].astype(int)
    
    liste_etab = sorted(df[col_etab].dropna().unique())

    # --- Filtres et Paramètres ---
    st.sidebar.header("🎯 Filtres et Paramètres")

    with st.sidebar.expander("🛠️ Gérer les listes d'établissements", expanded=False):
        st.caption("Modifiez les listes ci-dessous. Les changements seront mémorisés d'une session à l'autre.")
        
        if st.button("🔄 Recharger la liste d'établissements par défaut", type="secondary"):
            if os.path.exists(INIT_CONFIG_FILE):
                try:
                    with open(INIT_CONFIG_FILE, "r", encoding="utf-8") as f:
                        init_data = json.load(f)
                    init_data = ensure_config_defaults(init_data)
                    save_config(init_data)
                    config = init_data
                    st.success("Listes par défaut rechargées !")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erreur lors du rechargement : {e}")
            else:
                st.error(f"Fichier {INIT_CONFIG_FILE} introuvable.")
                
        st.markdown("---")
        
        st.subheader("Alliances")
        cfg_udice = st.multiselect("Udice", liste_etab, default=config["alliances"].get("udice", []))
        cfg_init = st.multiselect("L'Initiative", liste_etab, default=config["alliances"].get("initiative", []))
        cfg_auref = st.multiselect("Auref", liste_etab, default=config["alliances"].get("auref", []))
        cfg_anvpca = st.multiselect("ANVPCA", liste_etab, default=config["alliances"].get("anvpca", []))
        
        st.subheader("Groupes (Code Éduc.)")
        cfg_sup = st.multiselect("Groupe Supérieur", liste_etab, default=config["groupes"].get("superieur", []))
        cfg_g1 = st.multiselect("Groupe I", liste_etab, default=config["groupes"].get("groupe_1", []))
        cfg_g2 = st.multiselect("Groupe II", liste_etab, default=config["groupes"].get("groupe_2", []))
        
        st.subheader("Typologies")
        cfg_sante = st.multiselect("Avec santé", liste_etab, default=config["typologies"].get("avec_sante", []))
        cfg_sans = st.multiselect("Sans santé", liste_etab, default=config["typologies"].get("sans_sante", []))
        cfg_sci = st.multiselect("Scientifique/Médicale", liste_etab, default=config["typologies"].get("sciences_med", []))
        cfg_droit = st.multiselect("Droit et économie", liste_etab, default=config["typologies"].get("droit_eco", []))
        cfg_lettres = st.multiselect("Lettres et SHS", liste_etab, default=config["typologies"].get("lettres_shs", []))
        
        if st.button("💾 Enregistrer ces listes", type="primary"):
            config["alliances"] = {"udice": cfg_udice, "initiative": cfg_init, "auref": cfg_auref, "anvpca": cfg_anvpca}
            config["groupes"] = {"superieur": cfg_sup, "groupe_1": cfg_g1, "groupe_2": cfg_g2}
            config["typologies"] = {"avec_sante": cfg_sante, "sans_sante": cfg_sans, "sciences_med": cfg_sci, "droit_eco": cfg_droit, "lettres_shs": cfg_lettres}
            save_config(config)
            st.success("Listes mises à jour et sauvegardées !")
            st.rerun()

    if "multiselect_etabs" not in st.session_state:
        st.session_state["multiselect_etabs"] = []

    checkbox_keys = [
        "cb_udice", "cb_init", "cb_auref", "cb_anvpca",
        "cb_sup", "cb_g1", "cb_g2",
        "cb_sante", "cb_sans", "cb_sci", "cb_droit", "cb_lettres"
    ]

    saved_cb = config.get("checkboxes", {})
    for k in checkbox_keys:
        if k not in st.session_state:
            st.session_state[k] = saved_cb.get(k, False)

    def update_selection_from_checkboxes():
        mapping = {
            "cb_udice": config["alliances"].get("udice", []),
            "cb_init": config["alliances"].get("initiative", []),
            "cb_auref": config["alliances"].get("auref", []),
            "cb_anvpca": config["alliances"].get("anvpca", []),
            "cb_sup": config["groupes"].get("superieur", []),
            "cb_g1": config["groupes"].get("groupe_1", []),
            "cb_g2": config["groupes"].get("groupe_2", []),
            "cb_sante": config["typologies"].get("avec_sante", []),
            "cb_sans": config["typologies"].get("sans_sante", []),
            "cb_sci": config["typologies"].get("sciences_med", []),
            "cb_droit": config["typologies"].get("droit_eco", []),
            "cb_lettres": config["typologies"].get("lettres_shs", []),
        }
        
        groupes_coches = set()
        current_cb_state = {}
        
        for key, items in mapping.items():
            val = st.session_state.get(key, False)
            current_cb_state[key] = val
            if val:
                groupes_coches.update(items)
                
        valides = [e for e in sorted(list(groupes_coches)) if e in liste_etab]
        st.session_state["multiselect_etabs"] = valides
        
        config["checkboxes"] = current_cb_state
        save_config(config)

    if not st.session_state["multiselect_etabs"] and any(st.session_state.get(k, False) for k in checkbox_keys):
        update_selection_from_checkboxes()

    st.sidebar.subheader("🚀 Alliances d'universités")
    st.sidebar.checkbox("🎓 Alliance Udice", key="cb_udice", on_change=update_selection_from_checkboxes)
    st.sidebar.checkbox("✨ Alliance L'Initiative", key="cb_init", on_change=update_selection_from_checkboxes)
    st.sidebar.checkbox("🏫 Alliance Auref", key="cb_auref", on_change=update_selection_from_checkboxes)
    st.sidebar.checkbox("🤝 ANVPCA", key="cb_anvpca", on_change=update_selection_from_checkboxes)
        
    st.sidebar.subheader("🏛️ Groupes - Code de l'éducation")
    st.sidebar.checkbox("💎 Groupe Supérieur", key="cb_sup", on_change=update_selection_from_checkboxes)
    st.sidebar.checkbox("🏢 Groupe I", key="cb_g1", on_change=update_selection_from_checkboxes)
    st.sidebar.checkbox("🏫 Groupe II", key="cb_g2", on_change=update_selection_from_checkboxes)

    st.sidebar.subheader("🧬 Typologie des établissements")
    st.sidebar.checkbox("🩺 Pluridisciplinaire avec santé", key="cb_sante", on_change=update_selection_from_checkboxes)
    st.sidebar.checkbox("🍃 Pluridisciplinaire sans santé", key="cb_sans", on_change=update_selection_from_checkboxes)
    st.sidebar.checkbox("🔬 Scientifique et/ou médicale", key="cb_sci", on_change=update_selection_from_checkboxes)
    st.sidebar.checkbox("⚖️ Tertiaire - Droit et économie", key="cb_droit", on_change=update_selection_from_checkboxes)
    st.sidebar.checkbox("📚 Tertiaire - Lettres et SHS", key="cb_lettres", on_change=update_selection_from_checkboxes)

    st.sidebar.markdown("---")
    
    etabs_selectionnes = st.sidebar.multiselect(
        "Sélection manuelle / ajustement :", 
        options=liste_etab, 
        key="multiselect_etabs"
    )
    
    valeur_stockee = config.get("etab_mis_en_evidence", "Aucune")
    options_surbrillance = ["Aucune"] + etabs_selectionnes
    if valeur_stockee != "Aucune" and valeur_stockee not in options_surbrillance:
        options_surbrillance.append(valeur_stockee)
        
    index_surbrillance = options_surbrillance.index(valeur_stockee) if valeur_stockee in options_surbrillance else 0

    etab_surbrillance = st.sidebar.selectbox(
        "Mettre en évidence l'établissement suivant : ",
        options=options_surbrillance,
        index=index_surbrillance,
        key="select_surbrillance"
    )

    if etab_surbrillance != config.get("etab_mis_en_evidence"):
        config["etab_mis_en_evidence"] = etab_surbrillance
        save_config(config)
    
    st.sidebar.markdown("---")
    st.sidebar.subheader("📅 Période d'analyse")
    min_annee, max_annee = int(df[col_annee].min()), int(df[col_annee].max())
    
    periode_stockee = config.get("periode_analyse")
    if periode_stockee and isinstance(periode_stockee, list) and len(periode_stockee) == 2:
        val_debut = max(min_annee, min(max_annee, periode_stockee[0]))
        val_fin = max(min_annee, min(max_annee, periode_stockee[1]))
        default_periode = (val_debut, val_fin)
    else:
        default_periode = (min_annee, max_annee)

    intervalle_annees = st.sidebar.slider(
        "Sélectionner l'intervalle d'années :", 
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
    options_selectbox = [str(a) for a in liste_annees_filtrees]
    if not options_selectbox: 
        options_selectbox = [str(a) for a in sorted(df[col_annee].unique(), reverse=True)]
    annee_selectionnee = st.sidebar.selectbox("Exercice cible pour les comparatifs bas :", options=options_selectbox, index=0 if options_selectbox else None)

##########################################################################################
# BLOC 3
##########################################################################################

    exclusions = [col_annee, col_etab, "uai_identifiant", "code_de_la_commune", "code_de_l_academie", "code_de_la_region", "rce", "vague", "commune", "academie", "region", "etablissement_id_paysage", "source"]
    colonnes_numeriques = df.select_dtypes(include=['number']).columns.tolist()
    indicateurs_presents = [c for c in colonnes_numeriques if c not in exclusions]
    
    labels_propres = {c: ' '.join([w.capitalize() for w in c.split('_')]) for c in indicateurs_presents}

    if indicateurs_presents:
        st.subheader("📉📈 Sélection des indicateurs de performance")
        
        inds_stockes = config.get("indicateurs_choisis", [])
        valeurs_par_defaut = [ind for ind in inds_stockes if ind in indicateurs_presents]
        
        if not valeurs_par_defaut and "indicateurs_choisis" not in config:
            indicateur_par_defaut = "resultat_net_comptable"
            valeurs_par_defaut = [indicateur_par_defaut] if indicateur_par_defaut in indicateurs_presents else [indicateurs_presents[0]]
        
        indicateurs_choisis = st.multiselect(
            "Sélectionnez UN ou DEUX indicateurs financiers à croiser :", 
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
            # --- Options de la barre latérale ---
            st.sidebar.markdown("---")
            st.sidebar.subheader("⚙️ Options des graphiques comparatifs")

            orientation_choix = st.sidebar.radio(
                "Orientation des barres :",
                options=["Horizontale", "Verticale"],
                index=0 if config.get("orientation_barres", "Horizontale") == "Horizontale" else 1,
                horizontal=True,
                key="radio_orientation"
            )
            if orientation_choix != config.get("orientation_barres"):
                config["orientation_barres"] = orientation_choix
                save_config(config)

            afficher_valeurs = st.sidebar.checkbox(
                "Afficher les valeurs sur les barres",
                value=config.get("afficher_valeurs", False),
                key="cb_afficher_valeurs"
            )
            if afficher_valeurs != config.get("afficher_valeurs"):
                config["afficher_valeurs"] = afficher_valeurs
                save_config(config)

            nb_top = st.sidebar.slider(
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

            top_univ_seulement = st.sidebar.checkbox(
                "Ne comparer qu'aux universités", 
                value=config.get("top_univ_seulement", True),
                key="cb_top_univ"
            )
            if top_univ_seulement != config.get("top_univ_seulement"):
                config["top_univ_seulement"] = top_univ_seulement
                save_config(config)

            # --- Échelle axe Y (Évolution historique) ---
            st.sidebar.markdown("#### 📐 Échelle axe Y (Évolution)")
            activer_echelle_perso = st.sidebar.checkbox("Ajuster l'échelle (Évolution)", value=False, key="cb_echelle_evt")
            
            y_min_val, y_max_val = None, None
            if activer_echelle_perso:
                df_echantillon_evt = df[
                    (df[col_etab].isin(etabs_selectionnes)) & 
                    (df[col_annee] >= annee_debut) & 
                    (df[col_annee] <= annee_fin)
                ] if etabs_selectionnes else df[(df[col_annee] >= annee_debut) & (df[col_annee] <= annee_fin)]
                
                vals_evt = df_echantillon_evt[indicateurs_choisis].values.flatten()
                vals_evt = vals_evt[~pd.isna(vals_evt)]
                if len(vals_evt) > 0:
                    def_min_evt = float(vals_evt.min())
                    def_max_evt = float(vals_evt.max())
                    pas_evt = (def_max_evt - def_min_evt) / 20 if def_max_evt != def_min_evt else 100.0
                    
                    y_min_val = st.sidebar.number_input("Min axe Y (Évolution) :", value=def_min_evt, step=pas_evt, key="num_min_evt")
                    y_max_val = st.sidebar.number_input("Max axe Y (Évolution) :", value=def_max_evt, step=pas_evt, key="num_max_evt")

            # --- Cases à cocher des échelles indépendantes (Comparatifs) ---
            st.sidebar.markdown("#### 📏 Échelles (Comparatifs)")
            activer_echelle_sel = st.sidebar.checkbox("Ajuster l'échelle (Sélection)", value=False, key="cb_echelle_sel")
            activer_echelle_glob = st.sidebar.checkbox("Ajuster l'échelle (Top National)", value=False, key="cb_echelle_glob")

            # --- Graphique Évolution Historique (Courbes) ---
            st.write("---")
            st.write(f"## ⏱️ Évolution historique ({annee_debut} - {annee_fin})")
            st.write(f"### 📈 Évolution historique multilatérale ({annee_debut} - {annee_fin})")
            if etabs_selectionnes:
                df_evt = df[(df[col_etab].isin(etabs_selectionnes)) & (df[col_annee] >= annee_debut) & (df[col_annee] <= annee_fin)].sort_values(by=[col_etab, col_annee])
                df_evt[col_annee] = df_evt[col_annee].astype(str)
                df_melted = df_evt.melt(id_vars=[col_etab, col_annee], value_vars=indicateurs_choisis, var_name="Indicateur", value_name="Montant")
                df_melted["Indicateur"] = df_melted["Indicateur"].map(labels_propres)
                
                if len(etabs_selectionnes) == 1:
                    fig_line = px.line(df_melted, x=col_annee, y="Montant", color="Indicateur", title=f"Suivi annuel pour {etabs_selectionnes[0]}", markers=True)
                else:
                    fig_line = px.line(df_melted, x=col_annee, y="Montant", color=col_etab, line_dash="Indicateur", title="Comparatif historique croisé", markers=True)
                
                if activer_echelle_perso and y_min_val is not None and y_max_val is not None:
                    fig_line.update_yaxes(range=[y_min_val, y_max_val])

                if etab_surbrillance != "Aucune":
                    fig_line.for_each_trace(
                        lambda t: t.update(
                            line=dict(color="#E63946", width=6),
                            marker=dict(color="#E63946", size=10)
                        )
                        if (etab_surbrillance in t.name or len(etabs_selectionnes) == 1)
                        else t.update(line=dict(width=1.5), opacity=0.5)
                    )
                    
                st.plotly_chart(fig_line, use_container_width=True)

##########################################################################################
# BLOC 4
##########################################################################################

                # --- Graphique Évolution Agrégée (Barres verticales) ---
                st.write(f"### 📊 Évolution agrégée de la sélection ({annee_debut} - {annee_fin})")

                col_charges_pers = next((c for c in df.columns if labels_propres.get(c) == "Charges De Personnel" or c == "charges_de_personnel"), None)
                col_prod_enc = next((c for c in df.columns if labels_propres.get(c) == "Produits De Fonctionnement Encaissables" or c == "produits_de_fonctionnement_encaissables"), None)
                col_tresorerie = next((c for c in df.columns if labels_propres.get(c) == "Tresorerie" or c == "tresorerie"), None)
                col_charges_dec = next((c for c in df.columns if labels_propres.get(c) == "Charges De Fonctionnement Decaissables" or c == "charges_de_fonctionnement_decaissables"), None)
                col_fdr = next((c for c in df.columns if labels_propres.get(c) == "Fonds De Roulement Net Global" or c == "fonds_de_roulement_net_global"), None)

                liste_dfs_agg = []
                df_agg_export = pd.DataFrame()

                for ind in indicateurs_choisis:
                    df_evt[ind] = pd.to_numeric(df_evt[ind], errors='coerce')
                    ind_lower = ind.lower()

                    # CAS 1 : Ratio Dizambourg -> (Somme Charges De Personnel / Somme Produits De Fonctionnement Encaissables) * 100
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
                            st.error(f"⚠️ Colonnes manquantes pour Dizambourg : charges=`{col_charges_pers}`, produits=`{col_prod_enc}`.")
                            continue

                    # CAS 2 : Indicateurs en JOURS (Trésorerie en jours OU Fonds de roulement en jours)
                    elif "jour" in ind_lower:
                        est_treso = "tresorerie" in ind_lower
                        col_numerateur = col_tresorerie if est_treso else col_fdr
                        nom_numerateur = "Trésorerie" if est_treso else "Fonds de roulement net global"

                        if col_numerateur and col_charges_dec:
                            df_evt[col_numerateur] = pd.to_numeric(df_evt[col_numerateur], errors='coerce')
                            df_evt[col_charges_dec] = pd.to_numeric(df_evt[col_charges_dec], errors='coerce')
                            
                            df_valide = df_evt.dropna(subset=[col_numerateur, col_charges_dec]).copy()
                            df_valide = df_valide[df_valide[col_charges_dec] != 0]

                            df_temp = df_valide.groupby(col_annee, as_index=False)[[col_numerateur, col_charges_dec]].sum()
                            df_temp["Valeur_Agregee"] = (df_temp[col_numerateur] / df_temp[col_charges_dec].abs()) * 360
                            label_ind = f"{labels_propres[ind]} (Global 360j)"
                            df_temp["Texte_Valeur"] = df_temp["Valeur_Agregee"].apply(lambda x: formater_abrege(x, unite="j"))
                            df_temp["Detail_Popup"] = df_temp.apply(
                                lambda r: f"Total {nom_numerateur} : {formater_abrege(r[col_numerateur])} €<br>Total Charges décaissables : {formater_abrege(abs(r[col_charges_dec]))} €",
                                axis=1
                            )
                        else:
                            st.error(f"⚠️ Colonnes manquantes pour {labels_propres[ind]} : numérateur=`{col_numerateur}`, charges_dec=`{col_charges_dec}`.")
                            continue

                    # CAS 3 : Tous les autres indicateurs en somme (Résultat, CAF, Trésorerie en €, FDR en €...)
                    else:
                        df_temp = df_evt.groupby(col_annee, as_index=False)[ind].sum()
                        df_temp = df_temp.rename(columns={ind: "Valeur_Agregee"})
                        label_ind = f"{labels_propres[ind]} (Somme)"
                        df_temp["Texte_Valeur"] = df_temp["Valeur_Agregee"].apply(formater_abrege)
                        df_temp["Detail_Popup"] = "Somme directe de la sélection"

                    df_temp["Indicateur"] = label_ind
                    liste_dfs_agg.append(df_temp[[col_annee, "Valeur_Agregee", "Texte_Valeur", "Indicateur", "Detail_Popup"]])

##########################################################################################
# BLOC 5
##########################################################################################

                if liste_dfs_agg:
                    import plotly.graph_objects as go
                    from plotly.subplots import make_subplots

                    df_agg_final = pd.concat(liste_dfs_agg, ignore_index=True)

                    # Préparation du tableau croisé propre pour l'export Excel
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
                    
                    # Vérification par type OU par écart d'échelle (> 100)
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

                    # Création de la figure avec support natif du double axe Y
                    fig_bar_agg = make_subplots(specs=[[{"secondary_y": activer_double_axe}]])
                    couleurs_defaut = px.colors.qualitative.Plotly

                    for idx, ind_nom in enumerate(indicateurs_uniques):
                        df_sub = df_agg_final[df_agg_final["Indicateur"] == ind_nom]
                        est_axe_secondaire = activer_double_axe and (idx == max_par_ind.index(min(max_par_ind)))

                        fig_bar_agg.add_trace(
                            go.Bar(
                                x=df_sub[col_annee],
                                y=df_sub["Valeur_Agregee"],
                                name=ind_nom,
                                offsetgroup=str(idx),
                                marker_color=couleurs_defaut[idx % len(couleurs_defaut)],
                                text=df_sub["Texte_Valeur"] if afficher_valeurs else None,
                                textposition="outside" if afficher_valeurs else None,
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
                        title="Évolution agrégée sur l'ensemble des établissements sélectionnés",
                        barmode="group",
                        xaxis=dict(title="Exercice", type="category"),
                        legend=dict(title="Indicateur (Mode de calcul)"),
                        margin=dict(t=70) if afficher_valeurs else dict(t=50)
                    )

                    if activer_double_axe:
                        fig_bar_agg.update_yaxes(title_text="Somme (€)", secondary_y=False)
                        fig_bar_agg.update_yaxes(title_text="Jours / Ratio (%)", secondary_y=True, showgrid=False)
                    else:
                        fig_bar_agg.update_yaxes(title_text="Montant / Valeur", secondary_y=False)

                    st.plotly_chart(fig_bar_agg, use_container_width=True)
            else:
                df_agg_export = pd.DataFrame()
                st.info("💡 Sélectionnez des établissements à gauche pour tracer les courbes.")

##########################################################################################
# BLOC 6
##########################################################################################

            st.write("---")
            if annee_selectionnee:
                st.write(f"## 🏛️ Analyses comparatives (année {annee_selectionnee})")
                
                est_horizontal = (orientation_choix == "Horizontale")
                df_annee_base = df[df[col_annee] == int(annee_selectionnee)].copy()
                for ind in indicateurs_choisis:
                    df_annee_base[ind] = pd.to_numeric(df_annee_base[ind], errors='coerce')

                # --- Préparation des données du Graphique 1 (Sélection) ---
                df_sel_melted = pd.DataFrame()
                ordre_etabs = []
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
                    ordre_etabs = df_selection_clean[col_etab].tolist()
                    df_sel_melted = df_selection_clean.melt(
                        id_vars=[col_etab], 
                        value_vars=indicateurs_choisis, 
                        var_name="Indicateur", 
                        value_name="Montant"
                    ).dropna()
                    df_sel_melted["Indicateur"] = df_sel_melted["Indicateur"].map(labels_propres)

                # --- Préparation des données du Graphique 2 (Contexte National) ---
                df_glob_melted = pd.DataFrame()
                ordre_etabs_glob = []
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
                    ordre_etabs_glob = top_df[col_etab].tolist()
                    df_glob_melted = top_df.melt(
                        id_vars=[col_etab], 
                        value_vars=indicateurs_choisis, 
                        var_name="Indicateur", 
                        value_name="Montant"
                    ).dropna()
                    df_glob_melted["Indicateur"] = df_glob_melted["Indicateur"].map(labels_propres)

                # --- Saisie des bornes Min/Max indépendantes ---
                sel_min_val, sel_max_val = None, None
                if activer_echelle_sel and not df_sel_melted.empty:
                    def_min_sel = float(df_sel_melted["Montant"].min())
                    def_max_sel = float(df_sel_melted["Montant"].max())
                    pas_sel = (def_max_sel - def_min_sel) / 20 if def_max_sel != def_min_sel else 100.0
                    
                    sel_min_val = st.sidebar.number_input("Min (Sélection) :", value=def_min_sel, step=pas_sel, key="num_min_sel")
                    sel_max_val = st.sidebar.number_input("Max (Sélection) :", value=def_max_sel, step=pas_sel, key="num_max_sel")

                glob_min_val, glob_max_val = None, None
                if activer_echelle_glob and not df_glob_melted.empty:
                    def_min_glob = float(df_glob_melted["Montant"].min())
                    def_max_glob = float(df_glob_melted["Montant"].max())
                    pas_glob = (def_max_glob - def_min_glob) / 20 if def_max_glob != def_min_glob else 100.0
                    
                    glob_min_val = st.sidebar.number_input("Min (Top National) :", value=def_min_glob, step=pas_glob, key="num_min_glob")
                    glob_max_val = st.sidebar.number_input("Max (Top National) :", value=def_max_glob, step=pas_glob, key="num_max_glob")

##########################################################################################
# BLOC 7
##########################################################################################

                # --- Affichage des graphiques ---
                if est_horizontal:
                    graphe_col1, graphe_col2 = st.columns(2)
                else:
                    graphe_col1 = st.container()
                    graphe_col2 = st.container()

                with graphe_col1:
                    st.write("### 🎯 Zoom sur votre sélection")
                    if etabs_selectionnes:
                        if not df_sel_melted.empty:
                            df_sel_melted["Texte_Valeur"] = df_sel_melted["Montant"].apply(formater_abrege)

                            fig_bar_sel = px.bar(
                                df_sel_melted, 
                                x="Montant" if est_horizontal else col_etab, 
                                y=col_etab if est_horizontal else "Montant", 
                                color="Indicateur", 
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
                                fig_bar_sel.update_yaxes(categoryorder="array", categoryarray=ordre_etabs)
                                fig_bar_sel.update_layout(
                                    height=min(800, 300 + (len(ordre_etabs) * 25)),
                                    margin=dict(r=75) if afficher_valeurs else dict(r=20)
                                )
                                if activer_echelle_sel and sel_min_val is not None and sel_max_val is not None:
                                    fig_bar_sel.update_xaxes(range=[sel_min_val, sel_max_val])
                            else:
                                fig_bar_sel.update_xaxes(categoryorder="array", categoryarray=ordre_etabs, tickangle=-45)
                                fig_bar_sel.update_layout(
                                    height=550,
                                    margin=dict(t=70) if afficher_valeurs else dict(t=50)
                                )
                                if activer_echelle_sel and sel_min_val is not None and sel_max_val is not None:
                                    fig_bar_sel.update_yaxes(range=[sel_min_val, sel_max_val])
                            
                            if etab_surbrillance != "Aucune" and etab_surbrillance in df_sel_melted[col_etab].values:
                                for trace in fig_bar_sel.data:
                                    coords_etab = trace.y if est_horizontal else trace.x
                                    colors = ["#E63946" if val == etab_surbrillance else trace.marker.color for val in coords_etab]
                                    trace.marker.color = colors

                            st.plotly_chart(fig_bar_sel, use_container_width=True)
                        else: 
                            st.warning("Aucune donnée disponible.")
                    else: 
                        st.info("💡 Sélectionnez des établissements.")
                
                with graphe_col2:
                    st.write("###  🇫🇷 Contexte national global")
                    if not df_global_clean.empty:
                        if not df_glob_melted.empty:
                            df_glob_melted["Texte_Valeur"] = df_glob_melted["Montant"].apply(formater_abrege)

                            fig_bar_glob = px.bar(
                                df_glob_melted, 
                                x="Montant" if est_horizontal else col_etab, 
                                y=col_etab if est_horizontal else "Montant", 
                                color="Indicateur", 
                                barmode="group", 
                                orientation='h' if est_horizontal else 'v', 
                                title="Top National",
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
                                fig_bar_glob.update_yaxes(categoryorder="array", categoryarray=ordre_etabs_glob)
                                fig_bar_glob.update_layout(
                                    height=min(800, 300 + (nb_top * 20)),
                                    margin=dict(r=75) if afficher_valeurs else dict(r=20)
                                )
                                if activer_echelle_glob and glob_min_val is not None and glob_max_val is not None:
                                    fig_bar_glob.update_xaxes(range=[glob_min_val, glob_max_val])
                            else:
                                fig_bar_glob.update_xaxes(categoryorder="array", categoryarray=ordre_etabs_glob, tickangle=-45)
                                fig_bar_glob.update_layout(
                                    height=550,
                                    margin=dict(t=70) if afficher_valeurs else dict(t=50)
                                )
                                if activer_echelle_glob and glob_min_val is not None and glob_max_val is not None:
                                    fig_bar_glob.update_yaxes(range=[glob_min_val, glob_max_val])
                            
                            if etab_surbrillance != "Aucune" and etab_surbrillance in df_glob_melted[col_etab].values:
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
                    
            st.write("---")
            df_table = df[(df[col_annee] >= annee_debut) & (df[col_annee] <= annee_fin)].copy()
            if etabs_selectionnes: 
                df_table = df_table[df_table[col_etab].isin(etabs_selectionnes)]
            
            try:
                buffer = io.BytesIO()
                with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                    df_table.to_excel(writer, index=False, sheet_name='Données Filtrées')
                    if not df_agg_export.empty:
                        df_agg_export.to_excel(writer, index=False, sheet_name='Évolution Agrégée')
                buffer.seek(0)
                st.download_button(
                    label="📥 Télécharger les données (détaillées + agrégées) au format Excel", 
                    data=buffer, 
                    file_name="indicateurs_financiers_filtres.xlsx", 
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )
            except ImportError:
                st.warning("⚠️ Module openpyxl manquant pour Excel. Téléchargement CSV disponible ci-dessous :")
                col_dl1, col_dl2 = st.columns(2)
                with col_dl1:
                    csv_data = df_table.to_csv(index=False).encode('utf-8')
                    st.download_button(
                        label="📥 Télécharger les données détaillées (CSV)",
                        data=csv_data,
                        file_name="indicateurs_financiers_filtres.csv",
                        mime="text/csv"
                    )
                if not df_agg_export.empty:
                    with col_dl2:
                        csv_agg = df_agg_export.to_csv(index=False).encode('utf-8')
                        st.download_button(
                            label="📥 Télécharger l'évolution agrégée (CSV)",
                            data=csv_agg,
                            file_name="evolution_agregee.csv",
                            mime="text/csv"
                        )
                
            with st.expander("👀 Explorer la table brute des données"):
                df_table[col_annee] = df_table[col_annee].astype(str)
                st.dataframe(df_table)
    else: 
        st.warning("Aucun indicateur trouvé.")
else: 
    st.error("Le fichier de données est vide ou introuvable.")

