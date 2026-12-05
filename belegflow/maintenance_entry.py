import tkinter as tk

from tkinter import (
    ttk,
    filedialog,
    messagebox,
    simpledialog,
)

from pathlib import Path
from tempfile import TemporaryDirectory

from .main import DB_PATH
from .password_dialog import open_password_dialog
from .password_manager import verify_database
from .recovery_manager import (
    create_backup,
    inspect_backup,
    restore_backup,
    copy_verified,
)


def main():
    root = tk.Tk()
    root.title("BelegFlow AI - Wartungszentrale")
    root.geometry("540x570")
    root.minsize(480, 540)
    root.configure(bg="#111318")

    frame = tk.Frame(
        root,
        bg="#111318",
        padx=30,
        pady=25,
    )

    frame.pack(fill="both", expand=True)

    tk.Label(
        frame,
        text="STUDIO M360",
        fg="#EAB308",
        bg="#111318",
        font=("Segoe UI", 10, "bold"),
    ).pack(anchor="w")

    tk.Label(
        frame,
        text="Wartungszentrale",
        fg="#FFFFFF",
        bg="#111318",
        font=("Segoe UI", 25, "bold"),
    ).pack(anchor="w", pady=(8, 4))

    tk.Label(
        frame,
        text="Datensicherheit und Wiederherstellung",
        fg="#AEB5C2",
        bg="#111318",
    ).pack(anchor="w", pady=(0, 20))

    status = tk.StringVar(
        value="BelegFlow vor Wartungsarbeiten beenden."
    )

    def password(prompt):
        return simpledialog.askstring(
            "Datenbankpasswort",
            prompt,
            show="*",
            parent=root,
        )

    def run_operation(operation):
        try:
            status.set("Verarbeitung aktiv ...")
            root.update_idletasks()
            operation()

        except Exception:
            status.set("Vorgang fehlgeschlagen.")

            messagebox.showerror(
                "Wartungsfehler",
                (
                    "Der Vorgang konnte nicht "
                    "abgeschlossen werden.\n\n"
                    "Pruefe Passwort, Sicherungsdateien "
                    "und ob BelegFlow beendet ist."
                ),
                parent=root,
            )

    def backup():
        destination = filedialog.askdirectory(
            title="Sicherungsordner auswaehlen",
            parent=root,
        )

        if not destination:
            return

        secret = password("Aktuelles Passwort:")

        if secret is None:
            return

        result = create_backup(
            DB_PATH,
            Path(destination),
            secret,
        )

        status.set("Datensicherung erfolgreich.")

        messagebox.showinfo(
            "Sicherung erstellt",
            str(result),
            parent=root,
        )

    def verify():
        folder = filedialog.askdirectory(
            title="BelegFlow-Sicherung auswaehlen",
            parent=root,
        )

        if not folder:
            return

        secret = password("Passwort der Sicherung:")

        if secret is None:
            return

        source, digest = inspect_backup(Path(folder))

        with TemporaryDirectory() as directory:
            candidate = (
                Path(directory) / "verification.db"
            )

            copy_verified(
                source,
                candidate,
                digest,
            )

            verify_database(candidate, secret)

        status.set("Sicherung erfolgreich geprueft.")

        messagebox.showinfo(
            "Integritaetspruefung",
            "Datei und Verschluesselung sind intakt.",
            parent=root,
        )

    def restore():
        folder = filedialog.askdirectory(
            title="Wiederherstellungsquelle",
            parent=root,
        )

        if not folder:
            return

        secret = password("Passwort der Sicherung:")

        if secret is None:
            return

        confirmation = simpledialog.askstring(
            "Wiederherstellung bestaetigen",
            (
                "Der aktuelle Datenbestand wird ersetzt.\n"
                "Das bisherige Original wird archiviert.\n\n"
                "Zur Bestaetigung RESTORE eingeben:"
            ),
            parent=root,
        )

        if confirmation != "RESTORE":
            status.set("Wiederherstellung abgebrochen.")
            return

        archive = restore_backup(
            DB_PATH,
            Path(folder),
            secret,
            confirmed=True,
        )

        status.set("Wiederherstellung erfolgreich.")

        messagebox.showinfo(
            "Wiederherstellung abgeschlossen",
            (
                "BelegFlow verwendet jetzt das Passwort "
                "der wiederhergestellten Sicherung.\n\n"
                "Originalarchiv:\n"
                + str(archive or "Nicht vorhanden")
            ),
            parent=root,
        )

    def change_password():
        root.destroy()
        open_password_dialog(DB_PATH)

    actions = (
        (
            "Datensicherung erstellen",
            lambda: run_operation(backup),
        ),
        (
            "Datensicherung pruefen",
            lambda: run_operation(verify),
        ),
        (
            "Datenbank wiederherstellen",
            lambda: run_operation(restore),
        ),
        (
            "Passwort aendern",
            change_password,
        ),
        (
            "Beenden",
            root.destroy,
        ),
    )

    for label, command in actions:
        ttk.Button(
            frame,
            text=label,
            command=command,
        ).pack(
            fill="x",
            ipady=9,
            pady=6,
        )

    tk.Label(
        frame,
        textvariable=status,
        fg="#EAB308",
        bg="#111318",
        wraplength=460,
        justify="left",
    ).pack(anchor="w", pady=(20, 0))

    root.mainloop()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
