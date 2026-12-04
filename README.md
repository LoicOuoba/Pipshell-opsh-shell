# opsh : mini-shell en Python

Projet 2 de Systèmes d'Exploitation (UIR/ESIN).
`opsh` est un interpréteur de commandes écrit en Python : il lit une commande,
la lance, et supporte builtins renommés, alias, variables, redirections,
pipes, arrière-plan et signaux.

## Prérequis

- Python 3 (testé sous Ubuntu)
- Aucune bibliothèque externe

## Lancer le shell

    git clone https://github.com/LoicOuoba/Pipshell-opsh-shell.git
    cd Pipshell-opsh-shell
    python3 opsh.py

Le prompt `opsh>` apparaît. Pour quitter : `quit`.

## Commandes

### Builtins

| bash | opsh | rôle |
|------|------|------|
| cd | go | changer de dossier |
| exit | quit | quitter le shell |
| pwd | path | afficher le dossier courant |
| echo | say | afficher du texte |
| help | info | afficher l'aide |
| history | past | afficher l'historique |
| (pipe) | -> | relier deux commandes |

Autres builtins : `osinfo`, `export`, `unset`, `env`, `alias`, `unalias`.

### Alias

| bash | opsh |
|------|------|
| ls | list |
| cat | show |
| cp | copy |
| mv | move |
| rm | del |
| mkdir | newdir |
| touch | newfile |

## Fonctionnalités

- Redirections : `>`, `>>`, `<`
- Pipes : `commande1 -> commande2`
- Arrière-plan : `commande &` (signaux SIGINT et SIGCHLD gérés)
- Variables : `$VAR`, `${VAR}`, `export`, `$?`, `$!`
- Substitution de commandes : `$(...)` et backticks
- Fichier de configuration `.opshrc`
- Historique et complétion
- Mode script : `python3 opsh.py script.opsh` (if / for / while)

## Exemples

    opsh> list
    opsh> go ..
    opsh> path
    opsh> say hello > f.txt
    opsh> show f.txt
    opsh> show f.txt -> wc -l
    opsh> sleep 10 &
    opsh> NOM=Ali
    opsh> say salut $NOM
    opsh> alias ll='ls -l'
    opsh> osinfo
    Systèmes d'Exploitation -- UIR/ESIN

## Organisation du code

- `opsh.py` : boucle principale (REPL), découpage par `->`, exécution
- `opsh_builtins.py` : builtins, variables, alias (`ShellState`, `expand_vars`, `expand_alias`)

## Répartition du travail

- Boucle REPL : (Amina KHABA)
- Exécution, redirections, signaux : (Jean-Marie Fabrice YAMEOGO)
- Builtins, alias, variables : (Loic Anael OUOBA)
- Substitution, historique, scripts : (Zineb JAZIRI)

## Pourquoi `go` (cd) est un builtin

Un processus fils ne peut pas changer le dossier courant de son parent.
`go` doit donc être exécuté par le shell lui-même (sans fork).
