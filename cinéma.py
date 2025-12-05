import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import os
from datetime import datetime
import pandas as pd
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

FILMS = {
    "Avengers: Endgame": 12.0,
    "Spider-Man": 10.0,
    "The Batman": 10.5,
}

SEANCES = ["10:00", "13:00", "16:00", "19:00", "22:00"]

USERS = {
    "admin": "adminpass",
    "etudiant": "etudiantpass",
    "client": "clientpass"
}

# Added student_id to header to persist which reservation used student tarif
CSV_HEADER = ["timestamp", "user", "film", "seance", "seats", "nb_billets", "total", "student_id"]

def save_reservations_to_csv(path, reservations_df):
    """Sauvegarde DataFrame pandas en CSV (utf-8)."""
    reservations_df.to_csv(path, index=False, encoding='utf-8')

def load_reservations_from_csv(path):
    """Charge CSV en DataFrame pandas (retourne DataFrame vide si fichier absent ou erreur)."""
    if not os.path.exists(path):
        return pd.DataFrame(columns=CSV_HEADER)
    try:
        df = pd.read_csv(path, encoding='utf-8', dtype=str)
        # garantir colonnes correctes
        for col in CSV_HEADER:
            if col not in df.columns:
                df[col] = ""
        # types
        df['nb_billets'] = pd.to_numeric(df['nb_billets'], errors='coerce').fillna(0).astype(int)
        df['total'] = pd.to_numeric(df['total'], errors='coerce').fillna(0.0).astype(float)
        df['seats'] = df['seats'].fillna("").astype(str)
        df['student_id'] = df['student_id'].fillna("").astype(str)
        return df[CSV_HEADER]
    except Exception as e:
        messagebox.showerror("Erreur chargement", f"Impossible de charger le fichier:\n{e}")
        return pd.DataFrame(columns=CSV_HEADER)

def load_student_list(path="students.csv"):
    """Charge la liste des IDs étudiants valides depuis students.csv (colonne student_id)."""
    if not os.path.exists(path):
        return set()
    try:
        df = pd.read_csv(path, dtype=str)
        if 'student_id' in df.columns:
            return set(df['student_id'].dropna().astype(str).str.strip().tolist())
        else:
            return set()
    except Exception:
        return set()

class CinemaApp(tk.Tk):
    def __init__(self, user):
        super().__init__()
        self.title("Réservation Billets - Mini Projet")
        self.geometry("900x650")
        self.configure(bg="#1f2937")
        self.user = user
        self.reservations_df = pd.DataFrame(columns=CSV_HEADER)

        # salle configuration
        self.rows = 6
        self.cols = 10
        self.seat_size = 30
        self.seat_padding = 6

        # seats_by_show maps (film||seance) -> dict[(r,c)] = state
        self.seats_by_show = {}
        self._init_all_shows()

        # student verification
        self.student_list = load_student_list("students.csv")  # set of valid student IDs
        self.student_checked_var = tk.BooleanVar(value=False)
        self.student_id_var = tk.StringVar(value="")
        self.student_verified = False

        # --- AUTO-VERIFY for account 'etudiant' ---
        if self.user.lower() == "etudiant":
            # auto enable student tariff for this account
            self.student_checked_var.set(True)
            self.student_verified = True
            self.student_id_var.set("compte_etudiant")  # label internally, not required

        self._style = ttk.Style(self)
        self._setup_style()

        self._create_menu()
        self._create_header()
        self._create_left_panel()
        self._create_right_panel()
        self._create_footer()

        self._load_current_show_map()
        self._draw_seats()

    def _setup_style(self):
        self._style.theme_use("clam")
        self._style.configure("TButton", font=("Segoe UI", 10), padding=6)
        self._style.configure("TLabel", background="#1f2937", foreground="#e5e7eb", font=("Segoe UI", 10))
        self._style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"), foreground="#ffd369")
        self._style.configure("Card.TFrame", background="#111827")
        self._style.configure("TCombobox", padding=4)

    def _create_menu(self):
        menubar = tk.Menu(self)
        filemenu = tk.Menu(menubar, tearoff=0)
        filemenu.add_command(label="Sauvegarder réservations...", command=self.menu_save)
        filemenu.add_command(label="Charger réservations...", command=self.menu_load)
        filemenu.add_separator()
        filemenu.add_command(label="Quitter", command=self.quit)
        menubar.add_cascade(label="Fichier", menu=filemenu)
        viewmenu = tk.Menu(menubar, tearoff=0)
        viewmenu.add_command(label="Voir statistiques", command=self.show_stats_window)
        menubar.add_cascade(label="Affichage", menu=viewmenu)
        helpmenu = tk.Menu(menubar, tearoff=0)
        helpmenu.add_command(label="A propos", command=self.menu_about)
        menubar.add_cascade(label="Aide", menu=helpmenu)
        self.config(menu=menubar)

    def _create_header(self):
        header = ttk.Frame(self, style="Card.TFrame", padding=(10,10))
        header.place(x=10, y=10, width=880, height=60)
        ttk.Label(header, text="🎬 Application de réservation", style="Title.TLabel").pack(side=tk.LEFT, padx=10)
        user_label = ttk.Label(header, text=f"Utilisateur : {self.user}")
        user_label.pack(side=tk.RIGHT, padx=10)
        user_label.configure(font=("Segoe UI", 10, "italic"))

    def _create_left_panel(self):
        left = ttk.Frame(self, style="Card.TFrame", padding=10)
        left.place(x=10, y=80, width=420, height=460)
        ttk.Label(left, text="Formulaire de réservation", font=("Segoe UI", 12, "bold")).pack(anchor=tk.W, pady=(0,8))
        ttk.Label(left, text="Choisir un film:").pack(anchor=tk.W)
        self.film_var = tk.StringVar(value=list(FILMS.keys())[0])
        film_combo = ttk.Combobox(left, textvariable=self.film_var, values=list(FILMS.keys()), state="readonly")
        film_combo.pack(fill=tk.X, pady=4)
        film_combo.bind("<<ComboboxSelected>>", lambda e: self._on_show_change())

        ttk.Label(left, text="Choisir une séance:").pack(anchor=tk.W, pady=(8,0))
        self.seance_var = tk.StringVar(value=SEANCES[0])
        seance_combo = ttk.Combobox(left, textvariable=self.seance_var, values=SEANCES, state="readonly")
        seance_combo.pack(fill=tk.X, pady=4)
        seance_combo.bind("<<ComboboxSelected>>", lambda e: self._on_show_change())

        ttk.Label(left, text="Nombre de billets:").pack(anchor=tk.W, pady=(8,0))
        self.nb_var = tk.StringVar(value="1")
        nb_entry = ttk.Entry(left, textvariable=self.nb_var)
        nb_entry.pack(fill=tk.X, pady=4)
        nb_entry.bind("<Return>", lambda e: self.calculate_price())

        self.total_label = ttk.Label(left, text="Prix total : 0.00 DT", font=("Segoe UI", 11, "bold"))
        self.total_label.pack(anchor=tk.W, pady=10)

        # -- student tarif UI --
        ttk.Checkbutton(left, text="Tarif étudiant (50%)", variable=self.student_checked_var,
                        command=self._on_student_checkbox).pack(anchor=tk.W, pady=(8,0))

        self._student_verify_frame = ttk.Frame(left)
        ttk.Label(self._student_verify_frame, text="Numéro carte étudiant:").grid(row=0, column=0, sticky=tk.W)
        student_entry = ttk.Entry(self._student_verify_frame, textvariable=self.student_id_var)
        student_entry.grid(row=0, column=1, padx=6)
        ttk.Button(self._student_verify_frame, text="Vérifier", command=self.verify_student).grid(row=0, column=2, padx=6)
        self.student_status_label = ttk.Label(self._student_verify_frame, text="", foreground="#ffd369")
        self.student_status_label.grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=(4,0))

        # hidden initially unless auto-verified for account 'etudiant'
        if self.student_verified:
            # don't show verify frame; show informative label instead
            self._student_verify_frame.pack_forget()
            self._student_auto_label = ttk.Label(left, text="Compte étudiant détecté — demi-tarif activé", foreground="#ffd369")
            self._student_auto_label.pack(anchor=tk.W, pady=(4,0))
        else:
            self._student_verify_frame.pack_forget()

        btn_frame = ttk.Frame(left, style="Card.TFrame")
        btn_frame.pack(fill=tk.X, pady=6)
        ttk.Button(btn_frame, text="Calculer", command=self.calculate_price).grid(row=0, column=0, padx=6)
        ttk.Button(btn_frame, text="Réserver", command=self.reserve).grid(row=0, column=1, padx=6)
        ttk.Button(btn_frame, text="Réinitialiser sélection sièges", command=self.reset_seats).grid(row=0, column=2, padx=6)

        ttk.Label(left, text="Réservations en mémoire:").pack(anchor=tk.W, pady=(12,0))
        self.res_listbox = tk.Listbox(left, height=7)
        self.res_listbox.pack(fill=tk.BOTH, expand=True, pady=6)

    def _create_right_panel(self):
        right = ttk.Frame(self, style="Card.TFrame", padding=10)
        right.place(x=440, y=80, width=450, height=460)
        ttk.Label(right, text="Plan de la salle (cliquez pour sélectionner)", font=("Segoe UI", 12, "bold")).pack(anchor=tk.W)
        self.canvas_frame = ttk.Frame(right)
        self.canvas_frame.pack(fill=tk.BOTH, expand=True, pady=8)
        canvas_w = (self.cols * (self.seat_size + self.seat_padding)) + 40
        canvas_h = (self.rows * (self.seat_size + self.seat_padding)) + 40
        self.seat_canvas = tk.Canvas(self.canvas_frame, width=canvas_w, height=canvas_h, bg="#0b1220", highlightthickness=0)
        self.seat_canvas.pack(side=tk.LEFT, padx=6, pady=4)
        self.seat_canvas.bind("<Button-1>", self.on_canvas_click)

        legend = ttk.Frame(right)
        legend.pack(fill=tk.X, pady=(6,0))
        for text, color in [("Libre", "#3b82f6"), ("Sélectionné", "#ffd369"), ("Pris", "#ef4444")]:
            box = tk.Canvas(legend, width=18, height=18)
            box.create_rectangle(0,0,18,18, fill=color, outline="")
            ttk.Label(legend, text="  " + text).pack(side=tk.LEFT, padx=8)

    def _create_footer(self):
        footer = ttk.Frame(self, style="Card.TFrame", padding=10)
        footer.place(x=10, y=550, width=880, height=90)
        ttk.Label(footer, text="Actions rapides:", font=("Segoe UI", 12, "bold")).pack(anchor=tk.W)
        fbtn_frame = ttk.Frame(footer)
        fbtn_frame.pack(anchor=tk.W, pady=6)
        ttk.Button(fbtn_frame, text="Sauvegarder maintenant", command=self.menu_save).pack(side=tk.LEFT, padx=6)
        ttk.Button(fbtn_frame, text="Charger fichier", command=self.menu_load).pack(side=tk.LEFT, padx=6)
        ttk.Button(fbtn_frame, text="Voir statistiques", command=self.show_stats_window).pack(side=tk.LEFT, padx=6)

    # ---------------------------
    # seats per show initialization
    # ---------------------------
    def _init_all_shows(self):
        for film in FILMS.keys():
            for seance in SEANCES:
                key = self._show_key(film, seance)
                d = {}
                for r in range(self.rows):
                    for c in range(self.cols):
                        d[(r,c)] = "free"
                self.seats_by_show[key] = d

    def _show_key(self, film, seance):
        return f"{film}||{seance}"

    def _get_current_show_map(self):
        key = self._show_key(self.film_var.get(), self.seance_var.get())
        return self.seats_by_show.setdefault(key, { (r,c): "free" for r in range(self.rows) for c in range(self.cols) })

    def _load_current_show_map(self):
        self.seat_map = self._get_current_show_map()

    def _on_show_change(self):
        self._load_current_show_map()
        self._draw_seats()
        self.calculate_price()

    def _seat_coords(self, r, c):
        x0 = 20 + c * (self.seat_size + self.seat_padding)
        y0 = 20 + r * (self.seat_size + self.seat_padding)
        x1 = x0 + self.seat_size
        y1 = y0 + self.seat_size
        return x0, y0, x1, y1

    def _draw_seats(self):
        self.seat_canvas.delete("all")
        for (r,c), state in self.seat_map.items():
            x0,y0,x1,y1 = self._seat_coords(r,c)
            if state == "free":
                color = "#3b82f6"
            elif state == "selected":
                color = "#ffd369"
            else: # taken
                color = "#ef4444"
            self.seat_canvas.create_rectangle(x0, y0, x1, y1, fill=color, outline="")
            self.seat_canvas.create_text((x0+x1)/2, (y0+y1)/2, text=f"{r+1}-{c+1}", fill="#021124", font=("Segoe UI", 8, "bold"))

    def on_canvas_click(self, event):
        x, y = event.x, event.y
        for (r,c), state in list(self.seat_map.items()):
            x0,y0,x1,y1 = self._seat_coords(r,c)
            if x0 <= x <= x1 and y0 <= y <= y1:
                if state == "taken":
                    messagebox.showwarning("Siège occupé", "Ce siège est déjà réservé pour ce film/séance.")
                    return
                self.seat_map[(r,c)] = "selected" if state == "free" else "free"
                self.after(10, self.calculate_price)
                break
        self._draw_seats()

    def reset_seats(self):
        for k in list(self.seat_map.keys()):
            if self.seat_map[k] == "selected":
                self.seat_map[k] = "free"
        self._draw_seats()

    # ---------------------------
    # student UI helpers
    # ---------------------------
    def _on_student_checkbox(self):
        # If logged-in user is 'etudiant', keep auto-verified and ignore toggles
        if self.user.lower() == "etudiant":
            self.student_checked_var.set(True)
            self.student_verified = True
            # ensure auto-label exists
            try:
                if not hasattr(self, "_student_auto_label"):
                    self._student_auto_label = ttk.Label(self, text="Compte étudiant détecté — demi-tarif activé", foreground="#ffd369")
                    # we must place it in left panel; simpler: recalc left by packing under header (approx)
                    # but better: do nothing here because label is created in _create_left_panel during init
            except Exception:
                pass
            # keep price updated
            self.calculate_price()
            return

        if self.student_checked_var.get():
            self._student_verify_frame.pack(fill=tk.X, pady=6)
        else:
            self._student_verify_frame.pack_forget()
            self.student_verified = False
            self.student_id_var.set("")
            self.student_status_label.config(text="")
            # remove auto label if present
            if hasattr(self, "_student_auto_label"):
                try:
                    self._student_auto_label.destroy()
                except Exception:
                    pass
            self.calculate_price()

    def verify_student(self):
        sid = self.student_id_var.get().strip()
        if not sid:
            messagebox.showwarning("Vérification", "Veuillez entrer le numéro de carte étudiant.")
            return
        if sid in self.student_list:
            self.student_verified = True
            self.student_status_label.config(text="Vérification OK ✅ (demi-tarif activé)")
            # show short notice (optional)
            messagebox.showinfo("Vérification", "Carte étudiante vérifiée. Demi-tarif activé.")
            self.calculate_price()
        else:
            self.student_verified = False
            self.student_status_label.config(text="Carte non reconnue ❌")
            messagebox.showerror("Vérification", "Carte étudiante non trouvée.")
            self.calculate_price()

    # ---------------------------
    # price / reserve
    # ---------------------------
    def calculate_price(self):
        film = self.film_var.get()
        try:
            nb = int(self.nb_var.get())
            if nb < 0:
                raise ValueError()
        except ValueError:
            messagebox.showerror("Entrée invalide", "Veuillez entrer un nombre valide de billets.")
            return
        unit = FILMS.get(film, 0.0)

        discount = 1.0
        if self.student_checked_var.get():
            if self.student_verified:
                discount = 0.5
            else:
                # checked but not verified -> price shown normal but user must verify to use demi-tarif
                discount = 1.0

        selected_seats = [f"{r+1}-{c+1}" for (r,c), s in self.seat_map.items() if s == "selected"]
        if selected_seats:
            total = len(selected_seats) * unit * discount
            label_suffix = " (demi-tarif étudiant)" if discount < 1 else ""
            self.total_label.configure(text=f"Prix total : {total:.2f} DT (sel. sièges {len(selected_seats)}){label_suffix}")
        else:
            total = nb * unit * discount
            suffix = " (demi-tarif étudiant)" if discount < 1 else ""
            self.total_label.configure(text=f"Prix total : {total:.2f} DT{suffix}")

    def reserve(self):
        film = self.film_var.get()
        seance = self.seance_var.get()
        try:
            nb = int(self.nb_var.get())
            if nb <= 0:
                messagebox.showerror("Erreur", "Nombre de billets doit être >= 1")
                return
        except ValueError:
            messagebox.showerror("Erreur", "Nombre de billets invalide")
            return

        # If user is 'etudiant', allow booking automatically (auto-verified)
        if self.user.lower() != "etudiant":
            # si étudiant coché mais pas vérifié -> bloquer réservation (sécurité)
            if self.student_checked_var.get() and not self.student_verified:
                messagebox.showerror("Erreur", "Vous avez sélectionné le tarif étudiant mais la carte n'a pas été vérifiée.")
                return

        selected = [ (r,c) for (r,c), s in self.seat_map.items() if s == "selected" ]
        if selected and len(selected) != nb:
            res = messagebox.askyesno("Confirmation", f"Vous avez sélectionné {len(selected)} sièges mais demandé {nb} billets.\nSouhaitez-vous continuer en réservant {len(selected)} billets?")
            if not res:
                return
            nb = len(selected)

        if not selected:
            free_positions = [pos for pos,st in self.seat_map.items() if st == "free"]
            if nb > len(free_positions):
                messagebox.showerror("Erreur", "Pas assez de sièges libres pour ce film/séance.")
                return
            selected = free_positions[:nb]

        # re-check for conflicts
        conflicted = [pos for pos in selected if self.seat_map.get(pos) == "taken"]
        if conflicted:
            messagebox.showerror("Erreur", f"Certains sièges ont été réservés entre-temps : {', '.join([f'{p[0]+1}-{p[1]+1}' for p in conflicted])}\nVeuillez re-sélectionner.")
            self._draw_seats()
            return

        # marquer pris
        for pos in selected:
            self.seat_map[pos] = "taken"
        self._draw_seats()

        seats_str = [f"{r+1}-{c+1}" for (r,c) in selected]
        unit = FILMS.get(film, 0.0)
        total = unit * nb
        if self.student_checked_var.get() and (self.student_verified or self.user.lower() == "etudiant"):
            total = total * 0.5

        reservation = {
            "timestamp": datetime.now().isoformat(timespec='seconds'),
            "user": self.user,
            "film": film,
            "seance": seance,
            "seats": ";".join(seats_str),
            "nb_billets": nb,
            "total": float(total),
            "student_id": self.student_id_var.get().strip() if (self.student_checked_var.get() and (self.student_verified or self.user.lower() == "etudiant")) else ""
        }

        # ajouter au DataFrame et listbox
        self.reservations_df = pd.concat([self.reservations_df, pd.DataFrame([reservation])], ignore_index=True)
        self.res_listbox.insert(tk.END, f"{reservation['timestamp']} | {film} | {nb} billets | {reservation['total']:.2f} DT")

        messagebox.showinfo("Réservation réussie", f"Réservation confirmée: {nb} billets pour {film}.\nSièges: {', '.join(seats_str)}")

        # reset selection (visually)
        self.after(50, lambda: [self.calculate_price(), self.reset_seats()])

    # ---------------------------
    # menus save / load
    # ---------------------------
    def menu_save(self):
        if self.reservations_df.empty:
            res = messagebox.askyesno("Aucune réservation", "Aucune réservation en mémoire. Voulez-vous quand même sauvegarder un fichier vide ?")
            if not res:
                return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")], title="Sauvegarder réservations")
        if path:
            save_reservations_to_csv(path, self.reservations_df)
            messagebox.showinfo("Sauvegardé", f"Réservations sauvegardées dans\n{path}")

    def menu_load(self):
        path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")], title="Charger réservations")
        if not path:
            return
        loaded_df = load_reservations_from_csv(path)
        if loaded_df is None or loaded_df.empty:
            messagebox.showinfo("Aucun enregistrement", "Aucun enregistrement trouvé dans le fichier.")
            return

        self.reservations_df = loaded_df.copy()
        self.res_listbox.delete(0, tk.END)
        for _, r in self.reservations_df.iterrows():
            self.res_listbox.insert(tk.END, f"{r['timestamp']} | {r['film']} | {r['nb_billets']} billets | {r['total']:.2f} DT")

        # reset all seat maps to free then apply taken seats from file
        for key in list(self.seats_by_show.keys()):
            for pos in list(self.seats_by_show[key].keys()):
                self.seats_by_show[key][pos] = "free"

        for _, r in self.reservations_df.iterrows():
            film = r['film']
            seance = r['seance']
            seats_field = r.get('seats', "")
            key = self._show_key(film, seance)
            if key not in self.seats_by_show:
                self.seats_by_show[key] = { (rr,cc): "free" for rr in range(self.rows) for cc in range(self.cols) }
            seats_map = self.seats_by_show[key]
            if seats_field:
                seats_list = seats_field.split(";")
                for seat_label in seats_list:
                    try:
                        rr, cc = [int(x)-1 for x in seat_label.split("-")]
                        if (rr,cc) in seats_map:
                            seats_map[(rr,cc)] = "taken"
                    except Exception:
                        pass

        self._load_current_show_map()
        self._draw_seats()
        messagebox.showinfo("Chargé", f"{len(self.reservations_df)} réservations chargées depuis\n{path}")

    def menu_about(self):
        messagebox.showinfo("À propos", "Mini-projet Réservation - Tkinter\nContient canvas, bind, menu, sauvegarde, tarif étudiant avec vérification.\nParfait pour validation de projet.")

    # ---------------------------
    # statistics (matplotlib)
    # ---------------------------
    def show_stats_window(self):
        stats = {}
        for _, r in self.reservations_df.iterrows():
            stats[r['film']] = stats.get(r['film'], 0) + int(r['nb_billets'])

        win = tk.Toplevel(self)
        win.title("Statistiques de ventes")
        win.geometry("600x420")
        win.configure(bg="#0b1220")

        fig = Figure(figsize=(6,4), dpi=100)
        ax = fig.add_subplot(111)
        films = list(FILMS.keys())
        values = [stats.get(f, 0) for f in films]
        bars = ax.bar(films, values)
        ax.set_title("Billets vendus par film")
        ax.set_ylabel("Billets vendus")
        ax.set_ylim(0, max(5, max(values)+1))
        for bar, val in zip(bars, values):
            ax.text(bar.get_x()+bar.get_width()/2, bar.get_height() + 0.1, str(val), ha='center')

        canvas = FigureCanvasTkAgg(fig, master=win)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

# ---------------------------
# Login window
# ---------------------------
class LoginWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Login - Réservation Cinéma")
        self.geometry("380x220")
        self.configure(bg="#0b1227")
        ttk.Style(self).configure("Login.TLabel", background="#0b1227", foreground="#ffd369", font=("Segoe UI", 12, "bold"))
        ttk.Label(self, text="Connexion", style="Login.TLabel").pack(pady=10)

        frm = ttk.Frame(self, padding=12)
        frm.pack(expand=True, fill=tk.BOTH)

        ttk.Label(frm, text="Nom d'utilisateur:").grid(row=0, column=0, sticky=tk.W, pady=6)
        self.user_var = tk.StringVar()
        user_entry = ttk.Entry(frm, textvariable=self.user_var)
        user_entry.grid(row=0, column=1)

        ttk.Label(frm, text="Mot de passe:").grid(row=1, column=0, sticky=tk.W, pady=6)
        self.pass_var = tk.StringVar()
        pass_entry = ttk.Entry(frm, textvariable=self.pass_var, show="*")
        pass_entry.grid(row=1, column=1)

        login_btn = ttk.Button(frm, text="Se connecter", command=self.try_login)
        login_btn.grid(row=2, column=0, columnspan=2, pady=10)
        self.bind("<Return>", lambda e: self.try_login())

    def try_login(self):
        u = self.user_var.get().strip()
        p = self.pass_var.get().strip()
        if u in USERS and USERS[u] == p:
            self.destroy()
            app = CinemaApp(user=u)
            app.mainloop()
        else:
            messagebox.showerror("Erreur", "Identifiants incorrects")

# ---------------------------
# Run
# ---------------------------
if __name__ == "__main__":
    login = LoginWindow()
    login.mainloop()
