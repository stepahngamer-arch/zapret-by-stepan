import ctypes
import os
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox, ttk
import winreg

# Определяем правильную папку и для .py, и для готового .exe
if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

os.chdir(BASE_DIR)

LIST_FILE = os.path.join(BASE_DIR, "my-list.txt")
WINWS_EXE = os.path.join(BASE_DIR, "winws.exe")
PROXY_FILE = os.path.join(BASE_DIR, "proxy.txt")
TG_PROXY_EXE = os.path.join(BASE_DIR, "TgWsProxy.exe") 

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False

if not is_admin():
    if getattr(sys, "frozen", False):
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, "", None, 1)
    else:
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, f'"{os.path.abspath(__file__)}"', None, 1)
    sys.exit()

STRATEGIES = {
    "Режим 1: Стандарт (YouTube + Сайты)": [
        "--wf-tcp=80,443", "--wf-udp=443", "--filter-tcp=80", "--hostlist=my-list.txt",
        "--dpi-desync=fake,split2", "--dpi-desync-autottl=2", "--dpi-desync-fooling=badseq", "--new",
        "--filter-tcp=443", "--hostlist=my-list.txt", "--dpi-desync=fake,multisplit",
        "--dpi-desync-split-pos=1,midsld", "--dpi-desync-autottl=2", "--dpi-desync-fooling=badseq",
        "--dpi-desync-fake-tls=tls_clienthello_www_google_com.bin", "--new",
        "--filter-udp=443", "--hostlist=my-list.txt", "--dpi-desync=fake",
        "--dpi-desync-repeats=6", "--dpi-desync-fake-quic=quic_initial_www_google_com.bin",
    ],
    "Режим 2: Усиленный (Twitter / X / Cloudflare)": [
        "--wf-tcp=80,443", "--wf-udp=443", "--filter-tcp=80", "--hostlist=my-list.txt",
        "--dpi-desync=fake,disorder2", "--dpi-desync-autottl=2", "--dpi-desync-fooling=md5sig", "--new",
        "--filter-tcp=443", "--hostlist=my-list.txt", "--dpi-desync=fake,disorder2",
        "--dpi-desync-split-pos=2", "--dpi-desync-autottl=2", "--dpi-desync-fooling=md5sig,badseq",
        "--dpi-desync-repeats=6", "--dpi-desync-fake-tls=tls_clienthello_www_google_com.bin", "--new",
        "--filter-udp=443", "--hostlist=my-list.txt", "--dpi-desync=fake",
        "--dpi-desync-repeats=8", "--dpi-desync-fake-quic=quic_initial_www_google_com.bin",
    ],
    "Режим 3: Агрессивный": [
        "--wf-tcp=80,443", "--wf-udp=443", "--filter-tcp=443", "--hostlist=my-list.txt",
        "--dpi-desync=multisplit", "--dpi-desync-split-seqovl=652", "--dpi-desync-split-pos=2",
        "--dpi-desync-split-seqovl-pattern=tls_clienthello_www_google_com.bin", "--new",
        "--filter-udp=443", "--hostlist=my-list.txt", "--dpi-desync=fake",
        "--dpi-desync-repeats=10", "--dpi-desync-fake-quic=quic_initial_www_google_com.bin",
    ],
    "Режим 4: Telegram (Обход + Звонки)": [
        "--wf-tcp=80,443,5222", "--wf-udp=443,3478,50000-50100",
        "--filter-tcp=443,5222", "--hostlist=my-list.txt", "--ipset=ipset-telegram.txt",
        "--dpi-desync=fake,split2", "--dpi-desync-autottl=2", "--dpi-desync-fooling=badseq",
        "--dpi-desync-fake-tls=tls_clienthello_www_google_com.bin", "--new",
        "--filter-udp=443", "--hostlist=my-list.txt", "--ipset=ipset-telegram.txt",
        "--dpi-desync=fake", "--dpi-desync-repeats=6", "--dpi-desync-fake-quic=quic_initial_www_google_com.bin",
    ],
}

class ZapretLauncher:
    def __init__(self, root):
        self.root = root
        self.root.title("My Zapret + Proxy Launcher v3.4") 
        self.root.geometry("450x820") # Чуть увеличили высоту под чекбокс
        self.root.resizable(False, False)
        self.root.configure(bg="#1e1e2e")

        tk.Label(root, text="⚡ MY ZAPRET & PROXY", font=("Segoe UI", 16, "bold"), bg="#1e1e2e", fg="#cdd6f4").pack(pady=(12, 5))

        # --- БЛОК 1: ZAPRET ---
        self.status_lbl = tk.Label(root, text="● ZAPRET: ВЫКЛЮЧЕН", font=("Segoe UI", 10, "bold"), bg="#1e1e2e", fg="#f38ba8")
        self.status_lbl.pack()

        self.strategy_var = tk.StringVar(value=list(STRATEGIES.keys())[3])
        ttk.Combobox(root, textvariable=self.strategy_var, values=list(STRATEGIES.keys()), state="readonly", width=46).pack(pady=(5, 8))

        btn_frame = tk.Frame(root, bg="#1e1e2e")
        btn_frame.pack(pady=3)

        tk.Button(btn_frame, text="▶ ВКЛ ZAPRET", font=("Segoe UI", 10, "bold"), bg="#a6e3a1", fg="#11111b", width=16, height=2, relief="flat", cursor="hand2", command=self.start_zapret).grid(row=0, column=0, padx=6)
        tk.Button(btn_frame, text="⏹ ВЫКЛ ZAPRET", font=("Segoe UI", 10, "bold"), bg="#f38ba8", fg="#11111b", width=16, height=2, relief="flat", cursor="hand2", command=self.stop_zapret).grid(row=0, column=1, padx=6)

        # --- БЛОК 2: СИСТЕМНЫЙ ПРОКСИ ---
        tk.Frame(root, height=2, bg="#313244").pack(fill="x", padx=25, pady=(10, 8))
        
        self.proxy_status_lbl = tk.Label(root, text="● СИСТЕМНЫЙ ПРОКСИ: ВЫКЛЮЧЕН", font=("Segoe UI", 10, "bold"), bg="#1e1e2e", fg="#f38ba8")
        self.proxy_status_lbl.pack()

        proxy_input_frame = tk.Frame(root, bg="#1e1e2e")
        proxy_input_frame.pack(pady=(2, 0))

        self.proxy_entry = tk.Entry(proxy_input_frame, font=("Consolas", 10), width=25, bg="#313244", fg="#cdd6f4", insertbackground="white", relief="flat", justify="center")
        self.proxy_entry.grid(row=0, column=0, ipady=3, padx=(0, 5))

        tk.Button(proxy_input_frame, text="🌐 ВКЛ", font=("Segoe UI", 9, "bold"), bg="#89b4fa", fg="#11111b", relief="flat", cursor="hand2", command=self.enable_proxy).grid(row=0, column=1, ipady=2, padx=(0, 5))
        tk.Button(proxy_input_frame, text="✖ ВЫКЛ", font=("Segoe UI", 9, "bold"), bg="#45475a", fg="#cdd6f4", relief="flat", cursor="hand2", command=self.disable_proxy).grid(row=0, column=2, ipady=2)

        # --- БЛОК 3: ТЕЛЕГРАМ ПРОКСИ ---
        tk.Frame(root, height=2, bg="#313244").pack(fill="x", padx=25, pady=(10, 8))

        self.tg_status_lbl = tk.Label(root, text="● TG PROXY: ВЫКЛЮЧЕН", font=("Segoe UI", 10, "bold"), bg="#1e1e2e", fg="#f38ba8")
        self.tg_status_lbl.pack()

        tg_btn_frame = tk.Frame(root, bg="#1e1e2e")
        tg_btn_frame.pack(pady=5)

        tk.Button(tg_btn_frame, text="✈ ВКЛ TG PROXY", font=("Segoe UI", 10, "bold"), bg="#74c7ec", fg="#11111b", width=16, relief="flat", cursor="hand2", command=self.start_tg_proxy).grid(row=0, column=0, padx=6, ipady=4)
        tk.Button(tg_btn_frame, text="✖ ВЫКЛ TG PROXY", font=("Segoe UI", 10, "bold"), bg="#45475a", fg="#cdd6f4", width=16, relief="flat", cursor="hand2", command=self.stop_tg_proxy).grid(row=0, column=1, padx=6, ipady=4)

        # --- БЛОК 4: СПИСОК САЙТОВ ---
        tk.Frame(root, height=2, bg="#313244").pack(fill="x", padx=25, pady=(10, 8))

        input_frame = tk.Frame(root, bg="#1e1e2e")
        input_frame.pack()

        self.site_entry = tk.Entry(input_frame, font=("Segoe UI", 10), width=25, bg="#313244", fg="#cdd6f4", insertbackground="white", relief="flat")
        self.site_entry.grid(row=0, column=0, ipady=4, padx=(0, 6))
        self.site_entry.bind("<Return>", lambda event: self.add_site())

        tk.Button(input_frame, text="+ Добавить", font=("Segoe UI", 9, "bold"), bg="#cba6f7", fg="#11111b", width=11, relief="flat", cursor="hand2", command=self.add_site).grid(row=0, column=1, ipady=3)

        list_frame = tk.Frame(root, bg="#1e1e2e")
        list_frame.pack(pady=5)

        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.listbox = tk.Listbox(list_frame, font=("Consolas", 9), width=45, height=5, bg="#181825", fg="#cdd6f4", selectbackground="#45475a", relief="flat", yscrollcommand=scrollbar.set)
        self.listbox.pack(side=tk.LEFT)
        scrollbar.config(command=self.listbox.yview)

        # --- БЛОК 5: АВТОЗАГРУЗКА ---
        self.autostart_var = tk.BooleanVar(value=self.is_autostart_enabled())
        tk.Checkbutton(
            root, text="🚀 Запускать при старте Windows", 
            variable=self.autostart_var, command=self.toggle_autostart,
            font=("Segoe UI", 9, "bold"), bg="#1e1e2e", fg="#f9e2af", 
            selectcolor="#313244", activebackground="#1e1e2e", activeforeground="#f9e2af"
        ).pack(pady=(5, 2))

        self.load_saved_proxy()
        self.ensure_telegram_domains() 
        self.load_sites()
        self.check_status()

    # --- МЕТОДЫ АВТОЗАГРУЗКИ ---
    def is_autostart_enabled(self):
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ)
            winreg.QueryValueEx(key, "MyZapretLauncher")
            winreg.CloseKey(key)
            return True
        except FileNotFoundError:
            return False

    def toggle_autostart(self):
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_ALL_ACCESS)
        
        if self.autostart_var.get():
            # Если это EXE, путь к нему. Если .py - путь к питону и скрипту.
            if getattr(sys, 'frozen', False):
                exe_path = f'"{sys.executable}"'
            else:
                exe_path = f'"{sys.executable}" "{os.path.abspath(__file__)}"'
            
            winreg.SetValueEx(key, "MyZapretLauncher", 0, winreg.REG_SZ, exe_path)
        else:
            try:
                winreg.DeleteValue(key, "MyZapretLauncher")
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)

    # --- МЕТОДЫ УПРАВЛЕНИЯ TG ПРОКСИ ---
    def is_tg_proxy_running(self):
        try:
            output = subprocess.check_output('tasklist /FI "IMAGENAME eq TgWsProxy.exe"', shell=True, creationflags=subprocess.CREATE_NO_WINDOW).decode("cp866", errors="ignore")
            return "TgWsProxy.exe" in output
        except Exception:
            return False

    def start_tg_proxy(self):
        if not os.path.exists(TG_PROXY_EXE):
            messagebox.showerror("Ошибка", f"Файл TgWsProxy.exe не найден!\nПоложите его в папку:\n{BASE_DIR}")
            return
        
        self.stop_tg_proxy() 
        subprocess.Popen([TG_PROXY_EXE], creationflags=subprocess.CREATE_NO_WINDOW)
        self.tg_status_lbl.config(text="● TG PROXY: РАБОТАЕТ", fg="#74c7ec")

    def stop_tg_proxy(self):
        subprocess.run("taskkill /f /im TgWsProxy.exe", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        self.tg_status_lbl.config(text="● TG PROXY: ВЫКЛЮЧЕН", fg="#f38ba8")

    # --- МЕТОДЫ УПРАВЛЕНИЯ СИСТЕМНЫМ ПРОКСИ ---
    def load_saved_proxy(self):
        if os.path.exists(PROXY_FILE):
            with open(PROXY_FILE, "r", encoding="utf-8") as f:
                self.proxy_entry.insert(0, f.read().strip())

    def set_windows_proxy(self, enable, server=""):
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_WRITE) as key:
            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 1 if enable else 0)
            if enable and server:
                winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, server)
        ctypes.windll.wininet.InternetSetOptionW(0, 39, 0, 0)
        ctypes.windll.wininet.InternetSetOptionW(0, 37, 0, 0)

    def is_proxy_enabled(self):
        try:
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ) as key:
                val, _ = winreg.QueryValueEx(key, "ProxyEnable")
                return val == 1
        except Exception:
            return False

    def enable_proxy(self):
        addr = self.proxy_entry.get().strip()
        if ":" not in addr:
            messagebox.showwarning("Неверный формат", "Введи адрес прокси в формате IP:ПОРТ")
            return
        self.stop_zapret()
        with open(PROXY_FILE, "w", encoding="utf-8") as f:
            f.write(addr)
        self.set_windows_proxy(True, addr)
        self.proxy_status_lbl.config(text=f"● СИСТЕМНЫЙ ПРОКСИ: ВКЛ ({addr})", fg="#89b4fa")

    def disable_proxy(self):
        self.set_windows_proxy(False)
        self.proxy_status_lbl.config(text="● СИСТЕМНЫЙ ПРОКСИ: ВЫКЛЮЧЕН", fg="#f38ba8")

    # --- МЕТОДЫ ZAPRET И СПИСКА ---
    def ensure_telegram_domains(self):
        tg_domains = ["t.me", "telegram.org", "web.telegram.org", "telegram.me"]
        current_domains = []
        if os.path.exists(LIST_FILE):
            with open(LIST_FILE, "r", encoding="utf-8") as f:
                current_domains = [line.strip().lower() for line in f if line.strip()]
        missing = [d for d in tg_domains if d not in current_domains]
        if missing:
            with open(LIST_FILE, "a", encoding="utf-8") as f:
                if current_domains: f.write("\n")
                f.write("\n".join(missing) + "\n")

    def load_sites(self):
        self.listbox.delete(0, tk.END)
        if os.path.exists(LIST_FILE):
            with open(LIST_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip(): self.listbox.insert(tk.END, line.strip())

    def add_site(self):
        raw = self.site_entry.get().strip().lower()
        if not raw: return
        domain = raw.replace("https://", "").replace("http://", "").split("/")[0]
        if domain not in self.listbox.get(0, tk.END):
            with open(LIST_FILE, "a", encoding="utf-8") as f:
                f.write(f"\n{domain}")
            self.load_sites()
            if self.is_winws_running(): self.start_zapret()
        self.site_entry.delete(0, tk.END)

    def delete_site(self):
        selected = self.listbox.curselection()
        if not selected: return
        target = self.listbox.get(selected[0])
        domains = [d for d in self.listbox.get(0, tk.END) if d != target]
        with open(LIST_FILE, "w", encoding="utf-8") as f:
            f.write("\n".join(domains) + "\n")
        self.load_sites()
        if self.is_winws_running(): self.start_zapret()

    def is_winws_running(self):
        output = subprocess.check_output('tasklist /FI "IMAGENAME eq winws.exe"', shell=True, creationflags=subprocess.CREATE_NO_WINDOW).decode("cp866", errors="ignore")
        return "winws.exe" in output

    def check_status(self):
        if self.is_winws_running(): self.status_lbl.config(text="● ZAPRET: РАБОТАЕТ", fg="#a6e3a1")
        else: self.status_lbl.config(text="● ZAPRET: ВЫКЛЮЧЕН", fg="#f38ba8")

        if self.is_proxy_enabled(): self.proxy_status_lbl.config(text="● СИСТЕМНЫЙ ПРОКСИ: ВКЛЮЧЕН", fg="#89b4fa")
        else: self.proxy_status_lbl.config(text="● СИСТЕМНЫЙ ПРОКСИ: ВЫКЛЮЧЕН", fg="#f38ba8")

        if self.is_tg_proxy_running(): self.tg_status_lbl.config(text="● TG PROXY: РАБОТАЕТ", fg="#74c7ec")
        else: self.tg_status_lbl.config(text="● TG PROXY: ВЫКЛЮЧЕН", fg="#f38ba8")

        self.root.after(2000, self.check_status)

    def start_zapret(self):
        if not os.path.exists(WINWS_EXE):
            messagebox.showerror("Ошибка", "Файл winws.exe не найден!")
            return
        if self.is_proxy_enabled(): self.disable_proxy()
        subprocess.run("taskkill /f /im winws.exe", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        subprocess.Popen([WINWS_EXE] + STRATEGIES[self.strategy_var.get()], creationflags=subprocess.CREATE_NO_WINDOW)
        self.status_lbl.config(text="● ZAPRET: РАБОТАЕТ", fg="#a6e3a1")

    def stop_zapret(self):
        subprocess.run("taskkill /f /im winws.exe", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        self.status_lbl.config(text="● ZAPRET: ВЫКЛЮЧЕН", fg="#f38ba8")

if __name__ == "__main__":
    root = tk.Tk()
    app = ZapretLauncher(root)
    root.mainloop()
