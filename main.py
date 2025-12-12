import psutil
import subprocess
import ttkbootstrap as ttk
from ttkbootstrap.constants import *
from datetime import datetime
import threading
import time
import os

# ===================== UTILITAIRES ===================== #

def get_process_ports():
    ports = {}
    try:
        output = subprocess.check_output(
            ["lsof", "-i", "-P", "-n"], stderr=subprocess.DEVNULL
        ).decode()

        for line in output.split("\n"):
            parts = line.split()
            if len(parts) > 8 and parts[1].isdigit() and ":" in parts[8]:
                pid = int(parts[1])
                port_info = parts[8].split(":")[-1]
                if port_info.isdigit():
                    ports[pid] = port_info
    except Exception:
        pass

    return ports


def load_processes():
    ports = get_process_ports()
    process_list = []

    for proc in psutil.process_iter(['pid', 'name', 'create_time']):
        try:
            pid = proc.info['pid']
            name = proc.info['name']
            start_time = datetime.fromtimestamp(proc.info['create_time']).strftime("%Y-%m-%d %H:%M:%S")
            port = ports.get(pid, "-")

            process_list.append({
                "name": name,
                "pid": pid,
                "port": port,
                "start_time": start_time
            })
        except:
            continue

    return process_list


# ===================== INTERFACE ===================== #

class ProcessManagerApp:
    def __init__(self):
        self.root = ttk.Window(
            title="Gestionnaire de Processus macOS (Modern UI)",
            themename="darkly",
            size=(900, 600)
        )

        self.auto_refresh_interval = 5
        self.running = True

        self.build_ui()
        self.start_auto_refresh()

        self.root.mainloop()

    # ---------------------- UI ---------------------- #
    def build_ui(self):
        filter_frame = ttk.Frame(self.root, padding=10)
        filter_frame.pack(fill=X)

        ttk.Label(filter_frame, text="Filtre nom :", width=12).pack(side=LEFT)
        self.name_filter = ttk.Entry(filter_frame, width=25)
        self.name_filter.pack(side=LEFT, padx=5)

        ttk.Label(filter_frame, text="Filtre port :", width=12).pack(side=LEFT)
        self.port_filter = ttk.Entry(filter_frame, width=10)
        self.port_filter.pack(side=LEFT, padx=5)

        ttk.Button(filter_frame, text="Appliquer filtres", bootstyle=INFO, command=self.refresh_table).pack(side=LEFT, padx=10)

        ttk.Label(filter_frame, text="Refresh (s) :", width=12).pack(side=LEFT)
        self.interval_entry = ttk.Entry(filter_frame, width=5)
        self.interval_entry.insert(0, "5")
        self.interval_entry.pack(side=LEFT)
        ttk.Button(filter_frame, text="Modifier", bootstyle=SECONDARY, command=self.change_interval).pack(side=LEFT, padx=5)

        columns = ("name", "pid", "port", "start_time")
        self.tree = ttk.Treeview(
            self.root,
            columns=columns,
            show="headings",
            bootstyle=SUCCESS
        )

        self.tree.heading("name", text="Nom du Processus")
        self.tree.heading("pid", text="PID")
        self.tree.heading("port", text="Port")
        self.tree.heading("start_time", text="Date de lancement")

        self.tree.column("name", width=250)
        self.tree.column("pid", width=70)
        self.tree.column("port", width=70)
        self.tree.column("start_time", width=200)

        self.tree.pack(fill=BOTH, expand=True, padx=10, pady=10)

        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(fill=X, pady=5)

        ttk.Button(btn_frame, text="🔄 Rafraîchir", bootstyle=PRIMARY, command=self.refresh_table).pack(side=LEFT, padx=5)
        ttk.Button(btn_frame, text="ℹ️ Détails", bootstyle=INFO, command=self.show_details).pack(side=LEFT, padx=5)
        ttk.Button(btn_frame, text="❌ Kill Process", bootstyle=DANGER, command=self.kill_selected).pack(side=LEFT, padx=5)

        self.refresh_table()

    # ---------------------- DETAILS ---------------------- #
    def show_details(self):
        selected = self.tree.selection()
        if not selected:
            return

        pid = int(self.tree.item(selected[0])['values'][1])

        try:
            proc = psutil.Process(pid)

            # Collecte des informations
            name = proc.name()
            exe = proc.exe() if proc.exe() else "N/A"
            cmd = " ".join(proc.cmdline()) if proc.cmdline() else "N/A"
            cpu = proc.cpu_percent(interval=0.1)
            mem_info = proc.memory_info().rss / (1024 * 1024)
            user = proc.username()
            threads = proc.num_threads()
            create_time = datetime.fromtimestamp(proc.create_time()).strftime("%Y-%m-%d %H:%M:%S")

            # Ports utilisés
            ports = []
            try:
                conns = proc.connections(kind='inet')
                for c in conns:
                    if c.laddr and c.laddr.port:
                        ports.append(str(c.laddr.port))
            except:
                pass

            ports = ", ".join(ports) if ports else "Aucun"

            # ----- Fenêtre modale -----
            detail_window = ttk.Toplevel(self.root)
            detail_window.title(f"Détails du process PID {pid}")
            detail_window.geometry("600x500")
            detail_window.resizable(False, False)

            frame = ttk.Frame(detail_window, padding=20)
            frame.pack(fill=BOTH, expand=True)

            infos = {
                "Nom": name,
                "PID": pid,
                "Utilisateur": user,
                "Chemin exécutable": exe,
                "Commande": cmd,
                "Ports": ports,
                "CPU (%)": cpu,
                "RAM (Mo)": f"{mem_info:.2f}",
                "Threads": threads,
                "Date lancement": create_time,
            }

            for k, v in infos.items():
                ttk.Label(frame, text=f"{k} :", font="-size 11 -weight bold").pack(anchor=W)
                ttk.Label(frame, text=v, wraplength=550).pack(anchor=W, pady=4)

            ttk.Button(detail_window, text="Fermer", bootstyle=INFO, command=detail_window.destroy).pack(pady=10)

        except Exception as e:
            print("Erreur :", e)

    # ---------------------- LOGIQUE ---------------------- #
    def refresh_table(self):
        processes = load_processes()

        name_filter = self.name_filter.get().lower()
        port_filter = self.port_filter.get()

        filtered = []
        for p in processes:
            if name_filter and name_filter not in p["name"].lower():
                continue
            if port_filter and port_filter != p["port"]:
                continue
            filtered.append(p)

        self.tree.delete(*self.tree.get_children())

        for p in filtered:
            self.tree.insert("", "end", values=(p["name"], p["pid"], p["port"], p["start_time"]))

    def kill_selected(self):
        selected = self.tree.selection()
        if not selected:
            return

        pid = int(self.tree.item(selected[0])['values'][1])
        try:
            psutil.Process(pid).kill()
            self.refresh_table()
        except Exception as e:
            print("Erreur :", e)

    # ---------------------- AUTO REFRESH ---------------------- #
    def start_auto_refresh(self):
        def loop():
            while self.running:
                time.sleep(self.auto_refresh_interval)
                self.refresh_table()

        thread = threading.Thread(target=loop, daemon=True)
        thread.start()

    def change_interval(self):
        try:
            new_value = int(self.interval_entry.get())
            self.auto_refresh_interval = max(1, new_value)
        except:
            pass


if __name__ == "__main__":
    ProcessManagerApp()

