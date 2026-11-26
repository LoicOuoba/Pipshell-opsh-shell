"""Exécution des processus : pipes, redirections, arrière-plan et signaux."""
import os
import shlex
import signal
import sys
from dataclasses import dataclass

from opsh_builtins import BUILTINS, expand_alias, try_assignment

# PID des processus lancés en arrière-plan et pas encore terminés
background_pids = set()


@dataclass
class StageSpec:
    """Une commande du pipeline, avec ses redirections."""
    argv: list
    stdin_file: str | None = None
    stdout_file: str | None = None
    append: bool = False


def _reap_children(signum=None, frame=None):
    """Récupère les fils d'arrière-plan terminés (évite les zombies)."""
    # On n'attend que ceux-là : run_line attend lui-même ceux du premier plan
    for pid in list(background_pids):
        try:
            done, _ = os.waitpid(pid, os.WNOHANG)
        except ChildProcessError:
            done = pid
        if done:
            background_pids.discard(pid)


def install_signal_handlers():
    """À appeler une fois au démarrage du shell."""
    signal.signal(signal.SIGCHLD, _reap_children)


def parse_stage(raw_stage):
    tokens = shlex.split(raw_stage)
    stage = StageSpec(argv=[])
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if token in ("<", ">", ">>"):
            if i + 1 >= len(tokens) or tokens[i + 1] in ("<", ">", ">>"):
                raise ValueError(f"fichier manquant après {token}")
            if token == "<":
                stage.stdin_file = tokens[i + 1]
            else:
                stage.stdout_file = tokens[i + 1]
                stage.append = token == ">>"
            i += 2
        else:
            stage.argv.append(token)
            i += 1
    if not stage.argv:
        raise ValueError("commande manquante")
    return stage


def parse_command_line(line):
    cleaned = line.strip()
    background = cleaned.endswith("&")
    if background:
        cleaned = cleaned[:-1].strip()
    if not cleaned:
        if background:
            raise ValueError("commande manquante avant &")
        return [], False
    return [parse_stage(part) for part in cleaned.split("->")], background


def _apply_redirections(stage):
    if stage.stdin_file:
        fd = os.open(stage.stdin_file, os.O_RDONLY)
        os.dup2(fd, 0)   # 0 = entrée standard
        os.close(fd)
    if stage.stdout_file:
        mode = os.O_APPEND if stage.append else os.O_TRUNC
        fd = os.open(stage.stdout_file, os.O_WRONLY | os.O_CREAT | mode, 0o644)
        os.dup2(fd, 1)   # 1 = sortie standard
        os.close(fd)


def _run_builtin_in_shell(stage, st):
    """Builtin seul : exécuté dans le shell (indispensable pour go et quit)."""
    sys.stdout.flush()
    saved_in, saved_out = os.dup(0), os.dup(1)
    try:
        _apply_redirections(stage)
        return BUILTINS[stage.argv[0]](stage.argv[1:], st)
    except OSError as e:
        os.write(2, f"opsh: {e.filename or ''}: {e.strerror}\n".encode())
        return 1
    finally:
        # On vide le tampon puis on remet le clavier et l'écran
        try:
            sys.stdout.flush()
        finally:
            os.dup2(saved_in, 0)
            os.dup2(saved_out, 1)
            os.close(saved_in)
            os.close(saved_out)


def _run_child(stage, i, pipes, background, st):
    """Code du fils : il se termine toujours ici, par exec ou _exit."""
    code = 1
    try:
        # En arrière-plan, Ctrl+C ne doit pas arrêter la commande
        signal.signal(signal.SIGINT,
                      signal.SIG_IGN if background else signal.SIG_DFL)
        signal.signal(signal.SIGCHLD, signal.SIG_DFL)
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # ignoré par Python
        if i > 0:
            os.dup2(pipes[i - 1][0], 0)
        if i < len(pipes):
            os.dup2(pipes[i][1], 1)
        for read_fd, write_fd in pipes:
            os.close(read_fd)
            os.close(write_fd)
        _apply_redirections(stage)
        if st and stage.argv[0] in BUILTINS:
            # Builtin dans un pipeline ou en arrière-plan : exécuté par le fils
            try:
                code = BUILTINS[stage.argv[0]](stage.argv[1:], st)
            except SystemExit as e:
                code = e.code
            sys.stdout.flush()
            return   # le bloc finally appelle os._exit(code)
        env = st.env if st else os.environ
        try:
            os.execvpe(stage.argv[0], stage.argv, env)
        except FileNotFoundError:
            code = 127
            os.write(2, f"opsh: {stage.argv[0]}: command not found\n".encode())
        except OSError as e:
            code = 126
            os.write(2, f"opsh: {stage.argv[0]}: {e.strerror}\n".encode())
    except OSError as e:
        os.write(2, f"opsh: {e.filename or ''}: {e.strerror}\n".encode())
    finally:
        os._exit(code)


def run_line(line, st=None):
    """Exécute une ligne et renvoie son code de retour."""
    try:
        stages, background = parse_command_line(line)
    except ValueError as e:
        os.write(2, f"opsh: erreur de syntaxe : {e}\n".encode())
        return 2
    if not stages:
        return 0
    if st:
        single = len(stages) == 1 and not background
        first = stages[0]
        if (single and not first.stdin_file and not first.stdout_file
                and try_assignment(first.argv, st)):
            return 0
        for stage in stages:
            stage.argv = expand_alias(stage.argv, st)
        if single and first.argv and first.argv[0] in BUILTINS:
            return _run_builtin_in_shell(first, st)

    sys.stdout.flush()   # évite que le fils réaffiche le tampon du père
    pipes = [os.pipe() for _ in range(len(stages) - 1)]
    # Le shell ignore Ctrl+C pendant qu'il lance et attend les commandes
    old_sigint = signal.signal(signal.SIGINT, signal.SIG_IGN)
    pids = []
    try:
        for i, stage in enumerate(stages):
            pid = os.fork()
            if pid == 0:
                _run_child(stage, i, pipes, background, st)
            pids.append(pid)
        # Le père doit fermer les pipes, sinon la fin de fichier n'arrive pas
        for read_fd, write_fd in pipes:
            os.close(read_fd)
            os.close(write_fd)

        if background:
            background_pids.update(pids)
            if st:
                st.last_bg_pid = pids[-1]   # pour $!
            print(f"[bg] pids: {pids}", flush=True)
            _reap_children()   # au cas où un fils est déjà terminé
            return 0

        last_code = 0
        for pid in pids:
            _, status = os.waitpid(pid, 0)
            last_code = os.waitstatus_to_exitcode(status)
        # Fils tué par un signal : même convention que Bash (128 + numéro)
        return 128 - last_code if last_code < 0 else last_code
    finally:
        signal.signal(signal.SIGINT, old_sigint)
