import json
import os

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from agent import config

DOSSIER_FIGURES = config.DOSSIER_RESULTATS / "figures"
ORDRE = list(config.VARIANTES)
FICHIER_PUISSANCE = config.DOSSIER_RESULTATS / "puissance_gpu.csv"


def puissance_moyenne_w():
    """Puissance GPU moyenne mesuree pendant l'evaluation (nvidia-smi), sinon TDP du CPU (28 W)."""
    if FICHIER_PUISSANCE.exists():
        mesures = pd.read_csv(FICHIER_PUISSANCE, skipinitialspace=True)
        colonne = [c for c in mesures.columns if c.startswith("power.draw")][0]
        valeurs = pd.to_numeric(mesures[colonne].astype(str).str.replace(" W", ""), errors="coerce").dropna()
        if len(valeurs):
            return float(valeurs.mean())
    return float(os.getenv("PUISSANCE_W", "28"))


PUISSANCE_W = puissance_moyenne_w()


def intervalle(valeurs, confiance=0.95):
    valeurs = np.asarray(valeurs, dtype=float)
    if len(valeurs) < 2:
        return 0.0
    return stats.t.ppf((1 + confiance) / 2, len(valeurs) - 1) * valeurs.std(ddof=1) / np.sqrt(len(valeurs))


def wilson(succes, n, z=1.96):
    if n == 0:
        return 0.0, 0.0
    p = succes / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    marge = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centre - marge, centre + marge


def tableau_variantes(runs):
    lignes = []
    for variante in [v for v in ORDRE if v in set(runs["variante"])]:
        r = runs[runs["variante"] == variante]
        taux_par_repetition = r.groupby("repetition")["succes"].mean()
        bas, haut = wilson(r["succes"].sum(), len(r))
        lignes.append({
            "variante": variante,
            "runs": len(r),
            "taux_succes_%": round(100 * r["succes"].mean(), 1),
            "IC95_wilson_%": f"[{100 * bas:.0f} ; {100 * haut:.0f}]",
            "ecart_type_entre_repetitions_%": round(100 * taux_par_repetition.std(ddof=1), 1) if len(taux_par_repetition) > 1 else 0,
            "latence_moy_s": round(r["duree_s"].mean(), 1),
            "latence_IC95_s": round(intervalle(r["duree_s"]), 1),
            "tokens_moy": round(r["tokens"].mean()),
            "tokens_ecart_type": round(r["tokens"].std(ddof=1)),
            "tokens_par_succes": round(r["tokens"].sum() / max(r["succes"].sum(), 1)),
            "energie_Wh_par_scenario": round(r["duree_s"].mean() * PUISSANCE_W / 3600, 2),
            "taux_pannes_%": round(100 * r["panne"].mean(), 1),
            "erreurs_appel_moy": round(r["erreurs_appel"].mean(), 2),
            "tentatives_moy": round(r["tentatives"].mean(), 2),
        })
    return pd.DataFrame(lignes)


def tableau_par_type(runs):
    return (runs.pivot_table(index="type", columns="variante", values="succes", aggfunc="mean") * 100).round(1)[
        [v for v in ORDRE if v in set(runs["variante"])]]


def figures(runs, couts):
    DOSSIER_FIGURES.mkdir(parents=True, exist_ok=True)
    variantes = [v for v in ORDRE if v in set(runs["variante"])]

    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    axes[0].boxplot([runs[runs.variante == v]["tokens"] for v in variantes], tick_labels=variantes)
    axes[0].set_title("Tokens par scenario")
    axes[1].boxplot([runs[runs.variante == v]["duree_s"] for v in variantes], tick_labels=variantes)
    axes[1].set_title("Latence par scenario (s)")
    fig.tight_layout()
    fig.savefig(DOSSIER_FIGURES / "boxplots_variantes.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 4))
    taux = [100 * runs[runs.variante == v]["succes"].mean() for v in variantes]
    erreurs = []
    for v in variantes:
        r = runs[runs.variante == v]
        bas, haut = wilson(r["succes"].sum(), len(r))
        erreurs.append([100 * r["succes"].mean() - 100 * bas, 100 * haut - 100 * r["succes"].mean()])
    ax.bar(variantes, taux, yerr=np.array(erreurs).T, capsize=6, color=["#8da0cb", "#66c2a5", "#fc8d62"][:len(variantes)])
    ax.set_ylabel("Taux de succes (%)")
    ax.set_ylim(0, 100)
    ax.set_title("Taux de succes (IC 95 % Wilson)")
    fig.tight_layout()
    fig.savefig(DOSSIER_FIGURES / "taux_succes.png", dpi=150)
    plt.close(fig)

    ok = couts[couts.status == "ok"]
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.hist(ok["total_tokens"], bins=30, color="#8da0cb")
    ax.set_xlabel("total_tokens par appel")
    ax.set_ylabel("Nombre d'appels")
    ax.set_title("Distribution des tokens par appel")
    fig.tight_layout()
    fig.savefig(DOSSIER_FIGURES / "histogramme_tokens_appel.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 4))
    for v in variantes:
        cumul = ok[ok.variante == v]["total_tokens"].cumsum()
        ax.plot(range(len(cumul)), cumul, label=v)
    ax.set_xlabel("Appels successifs")
    ax.set_ylabel("Tokens cumules")
    ax.set_title("Courbe cumulee des tokens")
    ax.legend()
    fig.tight_layout()
    fig.savefig(DOSSIER_FIGURES / "tokens_cumules.png", dpi=150)
    plt.close(fig)

    par_role = ok.groupby(["variante", "role"])["total_tokens"].sum().unstack(fill_value=0)
    par_role = par_role.reindex(variantes) / runs.groupby("variante").size().reindex(variantes).values[:, None]
    ax = par_role.plot(kind="bar", stacked=True, figsize=(7, 4), rot=0)
    ax.set_ylabel("Tokens moyens par scenario")
    ax.set_title("Repartition des tokens par role")
    ax.legend(title="role", loc="upper left", bbox_to_anchor=(1, 1))
    plt.tight_layout()
    plt.savefig(DOSSIER_FIGURES / "tokens_par_role.png", dpi=150)
    plt.close()

    par_scenario = runs.pivot_table(index="scenario_id", columns="variante", values="tokens", aggfunc="mean")[variantes]
    ax = par_scenario.plot(kind="bar", figsize=(9, 4), rot=0)
    ax.set_ylabel("Tokens moyens")
    ax.set_title("Tokens moyens par scenario et par variante")
    plt.tight_layout()
    plt.savefig(DOSSIER_FIGURES / "tokens_par_scenario.png", dpi=150)
    plt.close()


SEUIL_EMBALLEMENT = 4000


def tableau_emballements(couts):
    """Appels dont la generation depasse SEUIL_EMBALLEMENT tokens (le modele boucle jusqu'a remplir le contexte)."""
    ok = couts[couts.status == "ok"]
    emballes = ok[ok.completion_tokens > SEUIL_EMBALLEMENT]
    return pd.DataFrame([{
        "appels_emballes": len(emballes),
        "appels_total": len(ok),
        "tokens_generes_emballes": int(emballes.completion_tokens.sum()),
        "part_des_tokens_generes_%": round(100 * emballes.completion_tokens.sum() / ok.completion_tokens.sum(), 1),
        "latence_moy_emballe_s": round(emballes.latency_ms.mean() / 1000, 1) if len(emballes) else 0,
    }]), emballes[["call_id", "role", "completion_tokens", "latency_ms"]]


def tableau_critique(runs):
    """Verdicts de la critique (programme ou modele), confrontes aux tests caches pour les bugs."""
    lignes = []
    for run in runs[runs.variante != "simple"].itertuples():
        fichier = config.DOSSIER_AUDIT / f"{run.run_id}.jsonl"
        if not fichier.exists():
            continue
        critiques = [e for e in map(json.loads, fichier.read_text(encoding="utf-8").splitlines())
                     if e.get("evenement") == "critique"]
        for numero, e in enumerate(critiques):
            lignes.append({"run_id": run.run_id, "type": run.type, "source": e["source"], "verdict": e["verdict"],
                           "derniere": numero == len(critiques) - 1,
                           "tests_caches_ok": run.tests_caches_ok})
    critiques = pd.DataFrame(lignes)
    if critiques.empty:
        return critiques, 0
    resume = critiques.groupby(["source", "verdict"]).size().rename("nombre").reset_index()
    faux_rejets = int(((critiques.source == "modele") & (critiques.verdict == "rejete") & critiques.derniere
                       & (critiques.tests_caches_ok == 1)).sum())
    return resume, faux_rejets


def main():
    runs = pd.read_csv(config.DOSSIER_RESULTATS / "runs.csv")
    couts = pd.read_csv(config.FICHIER_COUTS)
    couts = couts[couts.run_id.isin(runs.run_id)]

    variantes = tableau_variantes(runs)
    par_type = tableau_par_type(runs)
    plus_couteux = (runs.sort_values("tokens", ascending=False)
                    [["run_id", "variante", "succes", "tokens", "appels", "duree_s"]].head(10))
    par_scenario = runs.groupby(["scenario_id", "variante"]).agg(
        succes=("succes", "mean"), tokens=("tokens", "mean"), duree_s=("duree_s", "mean")).round(2)

    ok = couts[couts.status == "ok"]
    resume_appels = pd.DataFrame([{
        "appels_ok": len(ok),
        "appels_en_erreur": int((couts.status != "ok").sum()),
        "prompt_tokens": int(ok.prompt_tokens.sum()),
        "completion_tokens": int(ok.completion_tokens.sum()),
        "total_tokens": int(ok.total_tokens.sum()),
        "latence_moy_appel_ms": round(ok.latency_ms.mean()),
        "debit_generation_tok_s": round(ok.completion_tokens.sum() / (ok.latency_ms.sum() / 1000), 2),
    }])

    tests = []
    for a, b in [("simple", "plan_critique"), ("plan_critique", "complet"), ("simple", "complet")]:
        if a in set(runs.variante) and b in set(runs.variante):
            pa = runs[runs.variante == a].sort_values("run_id")
            pb = runs[runs.variante == b].sort_values("run_id")
            tokens = stats.mannwhitneyu(pa["tokens"], pb["tokens"])
            discordants_ab = int(((pa["succes"].values == 1) & (pb["succes"].values == 0)).sum())
            discordants_ba = int(((pa["succes"].values == 0) & (pb["succes"].values == 1)).sum())
            mcnemar = stats.binomtest(min(discordants_ab, discordants_ba), discordants_ab + discordants_ba).pvalue \
                if discordants_ab + discordants_ba else 1.0
            tests.append({"comparaison": f"{a} vs {b}", "p_mcnemar_succes": round(mcnemar, 4),
                          "p_mannwhitney_tokens": round(tokens.pvalue, 4)})

    emballements, liste_emballes = tableau_emballements(couts)
    resume_critique, faux_rejets = tableau_critique(runs)
    figures(runs, couts)

    sortie = config.DOSSIER_RESULTATS / "synthese.md"
    with open(sortie, "w", encoding="utf-8") as f:
        f.write("# Synthese de l'evaluation\n\n")
        source = "moyenne mesuree par nvidia-smi" if FICHIER_PUISSANCE.exists() else "valeur fixe"
        f.write(f"Puissance utilisee pour l'energie : {PUISSANCE_W:.1f} W ({source}).\n\n")
        f.write("## Comparaison des variantes\n\n" + variantes.to_markdown(index=False) + "\n\n")
        f.write("## Taux de succes par type de scenario (%)\n\n" + par_type.to_markdown() + "\n\n")
        f.write("## Tests de significativite\n\n" + pd.DataFrame(tests).to_markdown(index=False) + "\n\n")
        f.write("## Appels au modele\n\n" + resume_appels.to_markdown(index=False) + "\n\n")
        f.write(f"## Emballements (plus de {SEUIL_EMBALLEMENT} tokens generes en un appel)\n\n"
                + emballements.to_markdown(index=False) + "\n\n" + liste_emballes.to_markdown(index=False) + "\n\n")
        f.write("## Verdicts de la critique\n\n" + resume_critique.to_markdown(index=False) + "\n\n"
                + f"Executions dont le dernier verdict est un rejet par le modele alors que les tests caches passent : "
                  f"{faux_rejets}\n\n")
        f.write("## Les 10 executions les plus couteuses\n\n" + plus_couteux.to_markdown(index=False) + "\n\n")
        f.write("## Detail par scenario\n\n" + par_scenario.to_markdown() + "\n")
    variantes.to_csv(config.DOSSIER_RESULTATS / "synthese_variantes.csv", index=False)
    print(sortie.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
