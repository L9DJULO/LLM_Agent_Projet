import json
from datetime import date
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from agent import config


class Memoire:
    def __init__(self, chemin=config.FICHIER_MEMOIRE, ecriture=True):
        self.chemin = Path(chemin)
        self.ecriture = ecriture
        source = self.chemin if self.chemin.exists() else config.FICHIER_MEMOIRE_INITIALE
        self.incidents = json.loads(source.read_text(encoding="utf-8")) if source.exists() else []

    def rechercher(self, ticket, k=2, seuil=config.SEUIL_MEMOIRE):
        if not self.incidents:
            return []
        textes = [f"{i['titre']} {i['resume']} {i['lecon']}" for i in self.incidents]
        vectoriseur = TfidfVectorizer(strip_accents="unicode", analyzer="char_wb",
                                      ngram_range=(3, 5), sublinear_tf=True)
        matrice = vectoriseur.fit_transform(textes + [ticket])
        scores = cosine_similarity(matrice[-1], matrice[:-1])[0]
        meilleurs = sorted(zip(scores, self.incidents), key=lambda x: x[0], reverse=True)[:k]
        return [{**incident, "score": round(float(score), 3)}
                for score, incident in meilleurs if score >= seuil]

    def ajouter(self, titre, resume, decision, fichiers, lecon):
        if not self.ecriture:
            return
        self.incidents.append({
            "id": f"INC-{len(self.incidents) + 1:03d}",
            "date": date.today().isoformat(),
            "titre": titre,
            "resume": resume,
            "decision": decision,
            "fichiers": fichiers,
            "lecon": lecon,
        })
        self.chemin.write_text(json.dumps(self.incidents, ensure_ascii=False, indent=2), encoding="utf-8")


def formater(incidents):
    return "\n".join(
        f"- [{i['id']}] {i['titre']} | decision : {i['decision']} | fichiers : "
        f"{', '.join(i['fichiers']) or 'aucun'} | lecon : {i['lecon']}"
        for i in incidents
    )
