from opsh_builtins import ShellState, expand_vars
from process_executor import run_line, install_signal_handlers


def main():
    print("Bienvenue dans opsh !")
    st = ShellState()
    install_signal_handlers()

    while True:
        try:
            line = input("opsh> ")
            if not line.strip():
                continue
            st.last_status = run_line(expand_vars(line, st), st)
        except KeyboardInterrupt:      # Ctrl+C au prompt
            print()
        except EOFError:               # Ctrl+D
            print("\nAu revoir !")
            break


if __name__ == "__main__":
    main()
