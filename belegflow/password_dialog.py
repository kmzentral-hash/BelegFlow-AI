import tkinter as tk

from tkinter import ttk, messagebox
from pathlib import Path

from .password_manager import rotate_password


def open_password_dialog(database_path: Path):
    root = tk.Tk()
    root.title("BelegFlow AI - Passwort aendern")
    root.geometry("480x480")
    root.resizable(False, False)
    root.configure(bg="#111318")

    style = ttk.Style(root)
    style.configure(
        "Password.TButton",
        padding=12,
    )

    frame = tk.Frame(
        root,
        bg="#111318",
        padx=30,
        pady=25,
    )

    frame.pack(fill="both", expand=True)

    tk.Label(
        frame,
        text="Passwort aendern",
        font=("Segoe UI", 21, "bold"),
        fg="#EAB308",
        bg="#111318",
    ).pack(anchor="w")

    tk.Label(
        frame,
        text=(
            "Der Verschluesselungsschluessel "
            "wird erneuert."
        ),
        fg="#AEB5C2",
        bg="#111318",
        wraplength=410,
        justify="left",
    ).pack(anchor="w", pady=(8, 18))

    fields = []

    for label in (
        "Aktuelles Passwort",
        "Neues Passwort",
        "Neues Passwort bestaetigen",
    ):
        tk.Label(
            frame,
            text=label,
            fg="#F1F5F9",
            bg="#111318",
            font=("Segoe UI", 10),
        ).pack(anchor="w")

        field = tk.Entry(
            frame,
            show="*",
            font=("Segoe UI", 13),
            bg="#252A34",
            fg="#FFFFFF",
            insertbackground="#FFFFFF",
            relief="flat",
        )

        field.pack(
            fill="x",
            ipady=7,
            pady=(5, 14),
        )

        fields.append(field)

    def clear_fields():
        for field in fields:
            field.delete(0, tk.END)

    def submit():
        old, new, confirmation = [
            field.get() for field in fields
        ]

        if not messagebox.askyesno(
            "Passwortwechsel",
            (
                "Passwort wirklich aendern?\n\n"
                "Die verschluesselte Sicherung "
                "behaelt das bisherige Passwort."
            ),
            parent=root,
        ):
            return

        button.configure(state="disabled")

        try:
            archive = rotate_password(
                database_path,
                old,
                new,
                confirmation,
            )

        except Exception:
            messagebox.showerror(
                "Passwortwechsel fehlgeschlagen",
                (
                    "Die Passwortaenderung konnte nicht "
                    "abgeschlossen werden.\n\n"
                    "Pruefe die Passwoerter und stelle "
                    "sicher, dass BelegFlow beendet ist."
                ),
                parent=root,
            )

        else:
            messagebox.showinfo(
                "Passwort erfolgreich geaendert",
                (
                    "Die Datenbank wurde erfolgreich "
                    "neu verschluesselt.\n\n"
                    "Sicherung:\n"
                    + str(archive)
                    + "\n\n"
                    "BelegFlow kann jetzt mit dem "
                    "neuen Passwort gestartet werden."
                ),
                parent=root,
            )

        finally:
            clear_fields()
            button.configure(state="normal")

    button = ttk.Button(
        frame,
        text="Passwort sicher aendern",
        style="Password.TButton",
        command=submit,
    )

    button.pack(fill="x", pady=(10, 0))

    fields[0].focus_set()
    root.mainloop()
