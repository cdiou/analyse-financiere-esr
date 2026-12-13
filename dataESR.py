import streamlit as st
import pandas as pd
import plotly.express as px
import json
import os
import io
from datetime import datetime

st.set_page_config(page_title="Indicateurs Financiers ESR", page_icon="📊", layout="wide")
st.title("📊 Analyse multi-indicateurs des opérateurs de l'ESR")

FICHIER_JSON = "fr-esr-operateurs-indicateurs-financiers.json"
CONFIG_FILE = "config_etablissements.json"
INIT_CONFIG_FILE = "config_etablissements_init.json"

# --- Gestion de la configuration persistante ---
def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

def load_config():
    # 1. Essayer de charger le fichier de configuration persistant
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if "checkboxes" not in data:
                    data["checkboxes"] = {}
                if "nb_top" not in data:
                    data["nb_top"] = 15
                if "top_univ_seulement" not in data:
                    data["top_univ_seulement"] = True
                return data
        except Exception as e:
            st.sidebar.error(f"Erreur de lecture de {CONFIG_FILE} : {e}")

    # 2. Sinon, charger le fichier initial d'initialisation
    if os.path.exists(INIT_CONFIG_FILE):
        try:
            with open(INIT_CONFIG_FILE, "r", encoding="utf-8") as f:
                init_data = json.load(f)
            if "checkboxes" not in init_data:
                init_data["checkboxes"] = {}
            if "nb_top" not in init_data:
                init_data["nb_top"] = 15
            if "top_univ_seulement" not in init_data:
                init_data["top_univ_seulement"] = True
            save_config(init_data)
            return init_data
        except Exception as e:
            st.sidebar.error(f"Erreur de lecture de {INIT_CONFIG_FILE} : {e}")

    # 3. Secours ultime si aucun fichier n'est trouvé
    fallback = {
        "alliances": {"udice": [], "initiative": [], "auref": [], "anvpca": []},
        "groupes": {"superieur": [], "groupe_1": [], "groupe_2": []},
        "typologies": {"avec_sante": [], "sans_sante": [], "sciences_med": [], "droit_eco": [], "lettres_shs": []},
        "etab_mis_en_evidence": "Aucune",
        "periode_analyse": None,
        "checkboxes": {},
        "nb_top": 15,
        "top_univ_seulement": True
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
url_ministere = "https://data.enseignementsup-recherche.gouv.fr/api/explore/v2.1/catalog/datasets/fr-esr-operateurs-indicateurs-financiers/exports/json/?lang=fr&timezone=Europe%2FBerlin"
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
        
        # --- Bouton de réinitialisation ---
        if st.button("🔄 Recharger la liste d'établissements par défaut", type="secondary"):
            if os.path.exists(INIT_CONFIG_FILE):
                try:
                    with open(INIT_CONFIG_FILE, "r", encoding="utf-8") as f:
                        init_data = json.load(f)
                    if "checkboxes" not in init_data:
                        init_data["checkboxes"] = {}
                    if "nb_top" not in init_data:
                        init_data["nb_top"] = 15
                    if "top_univ_seulement" not in init_data:
                        init_data["top_univ_seulement"] = True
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

    # --- Initialisation propre de l'état ---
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

    # --- Fonction de mise à jour automatique via callback ---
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

    # --- Checkboxes avec callbacks ---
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
    
    # Multiselect lié directement à la clé de session
    etabs_selectionnes = st.sidebar.multiselect(
        "Sélection manuelle / ajustement :", 
        options=liste_etab, 
        key="multiselect_etabs"
    )
    
    # --- Mise en évidence mémorisée et rétablie automatiquement ---
    valeur_stockee = config.get("etab_mis_en_evidence", "Aucune")
    
    options_surbrillance = ["Aucune"] + etabs_selectionnes
    if valeur_stockee != "Aucune" and valeur_stockee not in options_surbrillance:
        options_surbrillance.append(valeur_stockee)
        
    if valeur_stockee in options_surbrillance:
        index_surbrillance = options_surbrillance.index(valeur_stockee)
    else:
        index_surbrillance = 0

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

    exclusions = [col_annee, col_etab, "uai_identifiant", "code_de_la_commune", "code_de_l_academie", "code_de_la_region", "rce", "vague", "commune", "academie", "region", "etablissement_id_paysage", "source"]
    colonnes_numeriques = df.select_dtypes(include=['number']).columns.tolist()
    indicateurs_presents = [c for c in colonnes_numeriques if c not in exclusions]
    
    labels_propres = {c: ' '.join([w.capitalize() for w in c.split('_')]) for c in indicateurs_presents}
    
    st.sidebar.markdown("---")
    st.sidebar.subheader("⚙️ Options du graphique global")
    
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

    st.sidebar.markdown("#### 📐 Échelle axe Y (Évolution)")
    activer_echelle_perso = st.sidebar.checkbox("Ajuster l'échelle verticale (Min/Max)", value=False)
    
    y_min_val, y_max_val = None, None
    if activer_echelle_perso and indicateurs_presents:
        valeurs_possibles = df[indicateurs_presents].values.flatten()
        valeurs_possibles = valeurs_possibles[~pd.isna(valeurs_possibles)]
        if len(valeurs_possibles) > 0:
            borne_min_abs = float(valeurs_possibles.min())
            borne_max_abs = float(valeurs_possibles.max())
            marge = (borne_max_abs - borne_min_abs) * 0.1 if borne_max_abs != borne_min_abs else 1000
            
            slider_min = borne_min_abs - marge
            slider_max = borne_max_abs + marge
            
            y_min_val = st.sidebar.number_input("Valeur minimum axe Y :", value=slider_min, step=marge/10)
            y_max_val = st.sidebar.number_input("Valeur maximum axe Y :", value=slider_max, step=marge/10)

    if indicateurs_presents:
        st.subheader("📊 Sélection des indicateurs de performance")
        indicateur_par_defaut = "resultat_net_comptable"
        valeurs_par_defaut = [indicateur_par_defaut] if indicateur_par_defaut in indicateurs_presents else [indicateurs_presents[0]]
        
        indicateurs_choisis = st.multiselect("Sélectionnez UN ou DEUX indicateurs financiers à croiser :", options=indicateurs_presents, default=valeurs_par_defaut, format_func=lambda x: labels_propres[x])
        
        if not indicateurs_choisis:
            st.warning("⚠️ Veuillez sélectionner au moins un indicateur financier pour afficher les graphiques.")
        elif len(indicateurs_choisis) > 2:
            st.error("❌ Limitez votre sélection à deux indicateurs maximum.")
        else:
            st.write("---")
            st.write(f"## ⏱️ Évolution historique multilatérale ({annee_debut} - {annee_fin})")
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
            else:
                st.info("💡 Sélectionnez des établissements à gauche pour tracer les courbes.")

            st.write("---")
            if annee_selectionnee:
                st.write(f"## 🏛️ Analyses comparatives (année {annee_selectionnee})")
                graphe_col1, graphe_col2 = st.columns(2)
                df_annee_base = df[df[col_annee] == int(annee_selectionnee)].copy()
                
                # Conversion numérique explicite pour sécuriser le tri
                for ind in indicateurs_choisis:
                    df_annee_base[ind] = pd.to_numeric(df_annee_base[ind], errors='coerce')
                
                with graphe_col1:
                    st.write("### 🎯 Zoom sur votre sélection")
                    if etabs_selectionnes:
                        df_selection_clean = df_annee_base[df_annee_base[col_etab].isin(etabs_selectionnes)].copy()
                        
                        premier_ind = indicateurs_choisis[0]
                        
                        # 1. Sécuriser l'unicité par établissement (au cas où) et trier du plus petit au plus grand
                        # Dans un graphique horizontal Plotly, le 1er élément est en bas et le dernier est en haut
                        df_selection_clean = (
                            df_selection_clean.groupby(col_etab, as_index=False)[indicateurs_choisis]
                            .mean()
                            .sort_values(by=premier_ind, ascending=True, na_position="first")
                        )
                        ordre_etabs = df_selection_clean[col_etab].tolist()
                        
                        df_sel_melted = df_selection_clean.melt(
                            id_vars=[col_etab], 
                            value_vars=indicateurs_choisis, 
                            var_name="Indicateur", 
                            value_name="Montant"
                        ).dropna()
                        df_sel_melted["Indicateur"] = df_sel_melted["Indicateur"].map(labels_propres)
                        
                        if not df_sel_melted.empty:
                            fig_bar_sel = px.bar(
                                df_sel_melted, 
                                x="Montant", 
                                y=col_etab, 
                                color="Indicateur", 
                                barmode="group", 
                                orientation='h', 
                                title="Structure interne du groupe"
                            )
                            
                            # 2. Forcer l'ordre exact sur l'axe Y
                            fig_bar_sel.update_yaxes(
                                categoryorder="array", 
                                categoryarray=ordre_etabs
                            )
                            
                            hauteur_sel = min(800, 300 + (len(df_selection_clean) * 25))
                            fig_bar_sel.update_layout(height=hauteur_sel)
                            
                            if etab_surbrillance != "Aucune" and etab_surbrillance in df_sel_melted[col_etab].values:
                                for trace in fig_bar_sel.data:
                                    colors = ["#E63946" if y == etab_surbrillance else trace.marker.color for y in trace.y]
                                    trace.marker.color = colors

                            st.plotly_chart(fig_bar_sel, use_container_width=True)
                        else: 
                            st.warning("Aucune donnée disponible.")
                    else: 
                        st.info("💡 Sélectionnez des établissements.")
                
                with graphe_col2:
                    st.write("### 🌐 Contexte national global")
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
                        
                        # 1. Dédupliquer, prendre les N plus grands, puis inverser pour l'affichage (du plus petit au plus grand)
                        top_df = (
                            df_global_clean.groupby(col_etab, as_index=False)[indicateurs_choisis]
                            .mean()
                            .sort_values(by=premier_ind, ascending=False)
                            .head(nb_top)
                            .sort_values(by=premier_ind, ascending=True)
                        )
                        ordre_etabs_glob = top_df[col_etab].tolist()
                        
                        df_glob_melted = top_df.melt(
                            id_vars=[col_etab], 
                            value_vars=indicateurs_choisis, 
                            var_name="Indicateur", 
                            value_name="Montant"
                        ).dropna()
                        df_glob_melted["Indicateur"] = df_glob_melted["Indicateur"].map(labels_propres)
                        
                        if not df_glob_melted.empty:
                            fig_bar_glob = px.bar(
                                df_glob_melted, 
                                x="Montant", 
                                y=col_etab, 
                                color="Indicateur", 
                                barmode="group", 
                                orientation='h', 
                                title="Top National"
                            )
                            
                            # 2. Forcer l'ordre exact sur l'axe Y
                            fig_bar_glob.update_yaxes(
                                categoryorder="array", 
                                categoryarray=ordre_etabs_glob
                            )
                            
                            hauteur_glob = min(800, 300 + (nb_top * 20))
                            fig_bar_glob.update_layout(height=hauteur_glob)
                            
                            if etab_surbrillance != "Aucune" and etab_surbrillance in df_glob_melted[col_etab].values:
                                for trace in fig_bar_glob.data:
                                    colors = ["#E63946" if y == etab_surbrillance else trace.marker.color for y in trace.y]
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
                buffer.seek(0)
                st.download_button(
                    label="📥 Télécharger la sélection actuelle au format Excel", 
                    data=buffer, 
                    file_name="indicateurs_financiers_filtres.xlsx", 
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )
            except ImportError:
                st.warning("⚠️ Module openpyxl manquant pour Excel. Téléchargement CSV disponible ci-dessous :")
                csv_data = df_table.to_csv(index=False).encode('utf-8')
                st.download_button(
                    label="📥 Télécharger au format CSV",
                    data=csv_data,
                    file_name="indicateurs_financiers_filtres.csv",
                    mime="text/csv"
                )
                
            with st.expander("👀 Explorer la table brute des données"):
                df_table[col_annee] = df_table[col_annee].astype(str)
                st.dataframe(df_table)
    else: 
        st.warning("Aucun indicateur trouvé.")
else: 
    st.error("Le fichier de données est vide ou introuvable.")