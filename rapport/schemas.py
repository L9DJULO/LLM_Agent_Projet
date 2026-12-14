from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

DOSSIER = Path(__file__).resolve().parent / "figures"

COULEURS = {"llm": "#fde2c8", "programme": "#d9e8f5", "outil": "#dff0d8", "donnee": "#eeeeee"}


def boite(ax, x, y, texte, genre, largeur=2.2, hauteur=0.8):
    ax.add_patch(FancyBboxPatch((x - largeur / 2, y - hauteur / 2), largeur, hauteur,
                                boxstyle="round,pad=0.05", fc=COULEURS[genre], ec="#444444", lw=1))
    ax.text(x, y, texte, ha="center", va="center", fontsize=9)


def fleche(ax, depart, arrivee, texte="", courbe=0.0, style="-|>"):
    ax.add_patch(FancyArrowPatch(depart, arrivee, arrowstyle=style, mutation_scale=12, lw=1,
                                 color="#333333", connectionstyle=f"arc3,rad={courbe}"))
    if texte:
        ax.text((depart[0] + arrivee[0]) / 2, (depart[1] + arrivee[1]) / 2 + 0.15, texte,
                ha="center", fontsize=7.5, color="#333333")


def architecture():
    fig, ax = plt.subplots(figsize=(11, 6.2))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 7.4)
    ax.axis("off")

    boite(ax, 1.2, 6.6, "Ticket", "donnee", 1.6)
    boite(ax, 3.6, 6.6, "Anonymisation\n(emails, tel, secrets)", "programme")
    boite(ax, 6.2, 6.6, "Memoire\n(TF-IDF, incidents)", "programme")
    boite(ax, 6.2, 5.0, "Planificateur\n(LLM, MCP lecture)", "llm")
    boite(ax, 6.2, 3.5, "Executeur\n(LLM ReAct, MCP ecriture)", "llm")
    boite(ax, 6.2, 2.0, "Verification\n(pytest + diff)", "programme")
    boite(ax, 3.4, 2.0, "Critique\n(LLM relecteur)", "llm")
    boite(ax, 3.4, 0.5, "Conclusion\n(statut decide par le code)", "programme", 2.4)
    boite(ax, 11.0, 4.2, "Serveur MCP\nlister_fichiers, lire_fichier\ncarte_du_depot\nremplacer_texte, lancer_tests",
          "outil", 2.8, 1.3)
    boite(ax, 11.0, 2.2, "Copie isolee\nde taskflow", "donnee", 2.2)
    boite(ax, 11.0, 6.4, "llama.cpp local\nQwen2.5-3B Q4_K_M\n(appels des noeuds LLM)", "outil", 2.6, 1.0)
    boite(ax, 11.0, 0.5, "costs.csv\naudit .jsonl / .md", "donnee", 2.2)

    fleche(ax, (2.0, 6.6), (2.5, 6.6))
    fleche(ax, (4.7, 6.6), (5.1, 6.6))
    fleche(ax, (6.2, 6.2), (6.2, 5.4))
    ax.text(6.35, 5.8, "incidents utiles", fontsize=7.5)
    fleche(ax, (6.2, 4.6), (6.2, 3.9))
    ax.text(6.35, 4.25, "plan (etapes)", fontsize=7.5)
    fleche(ax, (6.2, 3.1), (6.2, 2.4))
    fleche(ax, (5.1, 2.0), (4.5, 2.0))
    fleche(ax, (3.4, 1.6), (3.4, 0.9))
    ax.text(3.55, 1.25, "accepte ou 2e tentative", fontsize=7.5)
    fleche(ax, (3.4, 2.4), (5.1, 4.9), courbe=-0.35)
    ax.text(3.2, 3.9, "rejete :\nnouvelle tentative", fontsize=7.5, ha="center")
    fleche(ax, (5.1, 5.2), (2.2, 0.5), courbe=0.45)
    ax.text(1.35, 3.2, "refus\n(ambigu ou\nhors perimetre)", fontsize=7.5, ha="center")
    fleche(ax, (7.3, 3.5), (9.6, 4.0), style="<|-|>")
    fleche(ax, (7.3, 5.0), (9.6, 4.4), style="<|-|>")
    ax.text(8.45, 5.05, "permissions lecture", fontsize=7.5, ha="center")
    ax.text(8.45, 3.35, "permissions ecriture", fontsize=7.5, ha="center")
    fleche(ax, (11.0, 3.55), (11.0, 2.6))
    fleche(ax, (4.6, 0.5), (9.9, 0.5))

    for i, (genre, nom) in enumerate([("llm", "appel au LLM"), ("programme", "code deterministe"),
                                       ("outil", "service local"), ("donnee", "donnee")]):
        ax.add_patch(FancyBboxPatch((7.6, 1.4 + i * 0.45), 0.35, 0.3, boxstyle="round,pad=0.02",
                                    fc=COULEURS[genre], ec="#444444"))
        ax.text(8.1, 1.55 + i * 0.45, nom, va="center", fontsize=8)

    fig.tight_layout()
    fig.savefig(DOSSIER / "architecture.png", dpi=170)
    plt.close(fig)


def variantes():
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4))
    chaines = {
        "simple": ["agent ReAct", "verifier", "conclure"],
        "plan_critique": ["planifier", "executer", "verifier", "critiquer", "conclure"],
        "complet": ["memoire", "planifier", "executer", "verifier", "critiquer", "conclure"],
    }
    for ax, (nom, noeuds) in zip(axes, chaines.items()):
        ax.set_xlim(0, 4)
        ax.set_ylim(0, 7)
        ax.axis("off")
        ax.set_title(nom, fontsize=11)
        for i, noeud in enumerate(noeuds):
            y = 6.2 - i * 1.15
            genre = "llm" if noeud in ("agent ReAct", "planifier", "executer", "critiquer") else "programme"
            boite(ax, 2, y, noeud, genre, 2.0, 0.6)
            if i:
                fleche(ax, (2, y + 0.85), (2, y + 0.3))
        if "critiquer" in noeuds:
            yc, yp = 6.2 - noeuds.index("critiquer") * 1.15, 6.2 - noeuds.index("planifier") * 1.15
            fleche(ax, (3.0, yc), (3.0, yp), "", courbe=0.6)
            ax.text(3.75, (yc + yp) / 2, "rejet", fontsize=8, ha="center")
    fig.tight_layout()
    fig.savefig(DOSSIER / "variantes.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    DOSSIER.mkdir(parents=True, exist_ok=True)
    architecture()
    variantes()
