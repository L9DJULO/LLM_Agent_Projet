import ast
import os
import subprocess
import sys
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

RACINE = Path(os.environ.get("RACINE_DEPOT", ".")).resolve()
MODE = os.environ.get("MODE_OUTILS", "lecture")
DOSSIERS_MODIFIABLES = ("taskflow/", "tests/")
TAILLE_MAX_LECTURE = 20000

serveur = MCPServer("outils-taskflow", instructions="Outils d'acces au depot taskflow, confines a une copie de travail.")


def chemin_sur(chemin: str) -> Path:
    cible = (RACINE / chemin).resolve()
    if cible != RACINE and RACINE not in cible.parents:
        raise ToolError(f"chemin refuse (hors du depot) : {chemin}")
    return cible


def relatif(chemin: Path) -> str:
    return chemin.relative_to(RACINE).as_posix()


@serveur.tool()
def lister_fichiers() -> list[str]:
    """Liste les fichiers Python du depot (chemins relatifs)."""
    fichiers = [relatif(p) for p in RACINE.rglob("*.py") if "__pycache__" not in p.parts]
    return sorted(fichiers)


@serveur.tool()
def lire_fichier(chemin: str) -> str:
    """Lit le contenu complet d'un fichier du depot. Exemple de chemin : taskflow/tasks.py"""
    cible = chemin_sur(chemin)
    if not cible.is_file():
        raise ToolError(f"fichier introuvable : {chemin}. Utilise lister_fichiers.")
    return cible.read_text(encoding="utf-8")[:TAILLE_MAX_LECTURE]


@serveur.tool()
def carte_du_depot() -> str:
    """Resume du depot : pour chaque module, ses classes et fonctions avec leur docstring."""
    lignes = []
    for chemin in lister_fichiers():
        if not chemin.startswith("taskflow/"):
            continue
        arbre = ast.parse((RACINE / chemin).read_text(encoding="utf-8"))
        lignes.append(chemin)
        for noeud in arbre.body:
            if isinstance(noeud, (ast.FunctionDef, ast.ClassDef)):
                doc = (ast.get_docstring(noeud) or "").split("\n")[0]
                genre = "class" if isinstance(noeud, ast.ClassDef) else "def"
                lignes.append(f"  {genre} {noeud.name} : {doc}")
    return "\n".join(lignes)


if MODE == "ecriture":

    @serveur.tool()
    def remplacer_texte(chemin: str, ancien: str, nouveau: str) -> str:
        """Remplace dans un fichier un passage exact (qui doit apparaitre une seule fois) par un nouveau texte. Seuls taskflow/ et tests/ sont modifiables."""
        if not chemin.replace("\\", "/").startswith(DOSSIERS_MODIFIABLES):
            raise ToolError("ecriture interdite : seuls taskflow/ et tests/ sont modifiables")
        cible = chemin_sur(chemin)
        if not cible.is_file():
            raise ToolError(f"fichier introuvable : {chemin}")
        contenu = cible.read_text(encoding="utf-8")
        if not ancien.strip():
            raise ToolError("le parametre ancien est vide")
        nombre = contenu.count(ancien)
        if nombre == 0 and contenu.count(ancien.strip()) == 1:
            ancien, nouveau, nombre = ancien.strip(), nouveau.strip(), 1
        if nombre == 0:
            raise ToolError("passage introuvable : relis le fichier et recopie le texte exact, indentation comprise")
        if nombre > 1:
            raise ToolError(f"passage present {nombre} fois : donne un passage plus long pour qu'il soit unique")
        nouveau_contenu = contenu.replace(ancien, nouveau, 1)
        try:
            ast.parse(nouveau_contenu)
        except SyntaxError as erreur:
            raise ToolError(f"modification refusee, le fichier ne serait plus du Python valide : {erreur}")
        cible.write_text(nouveau_contenu, encoding="utf-8")
        return f"OK : {chemin} modifie"

    @serveur.tool()
    def lancer_tests() -> str:
        """Lance la suite pytest du depot et renvoie le resultat."""
        env = {**os.environ, "PYTHONPATH": str(RACINE), "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            resultat = subprocess.run(
                [sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"],
                cwd=RACINE, env=env, capture_output=True, text=True, timeout=60,
            )
        except subprocess.TimeoutExpired:
            return "ECHEC : pytest a depasse 60 secondes"
        etat = "SUCCES" if resultat.returncode == 0 else "ECHEC"
        return f"{etat}\n{(resultat.stdout + resultat.stderr)[-1500:]}"


if __name__ == "__main__":
    serveur.run()
