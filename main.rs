#![windows_subsystem = "windows"]

use eframe::egui;
use std::fs;
use std::os::windows::process::CommandExt;
use std::path::PathBuf;
use std::process::{Command, Stdio};
use std::sync::mpsc::{self, Receiver};
use std::time::{Duration, Instant};
use std::io::{BufRead, BufReader};
use winreg::enums::*;
use winreg::RegKey;
use single_instance::SingleInstance;

use windows::core::PCWSTR;
use windows::Win32::Foundation::HWND;
use windows::Win32::Networking::WinInet::{
    InternetSetOptionW, INTERNET_OPTION_REFRESH, INTERNET_OPTION_SETTINGS_CHANGED,
};
use windows::Win32::UI::Shell::{IsUserAnAdmin, ShellExecuteW};
use windows::Win32::UI::WindowsAndMessaging::SW_SHOWNORMAL;

use tray_icon::{TrayIcon, TrayIconBuilder, Icon};

const CREATE_NO_WINDOW: u32 = 0x08000000;

const STRATEGIES: &[(&str, &[&str])] = &[
    ("Режим 1: Стандарт (YouTube + Сайты)", &[
        "--wf-tcp=80,443", "--wf-udp=443", "--filter-tcp=80", "--hostlist=my-list.txt",
        "--dpi-desync=fake,split2", "--dpi-desync-autottl=2", "--dpi-desync-fooling=badseq", "--new",
        "--filter-tcp=443", "--hostlist=my-list.txt", "--dpi-desync=fake,multisplit",
        "--dpi-desync-split-pos=1,midsld", "--dpi-desync-autottl=2", "--dpi-desync-fooling=badseq",
        "--dpi-desync-fake-tls=tls_clienthello_www_google_com.bin", "--new",
        "--filter-udp=443", "--hostlist=my-list.txt", "--dpi-desync=fake",
        "--dpi-desync-repeats=6", "--dpi-desync-fake-quic=quic_initial_www_google_com.bin",
    ]),
    ("Режим 2: Усиленный (Twitter / X / Cloudflare)", &[
        "--wf-tcp=80,443", "--wf-udp=443", "--filter-tcp=80", "--hostlist=my-list.txt",
        "--dpi-desync=fake,disorder2", "--dpi-desync-autottl=2", "--dpi-desync-fooling=md5sig", "--new",
        "--filter-tcp=443", "--hostlist=my-list.txt", "--dpi-desync=fake,disorder2",
        "--dpi-desync-split-pos=2", "--dpi-desync-autottl=2", "--dpi-desync-fooling=md5sig,badseq",
        "--dpi-desync-repeats=6", "--dpi-desync-fake-tls=tls_clienthello_www_google_com.bin", "--new",
        "--filter-udp=443", "--hostlist=my-list.txt", "--dpi-desync=fake",
        "--dpi-desync-repeats=8", "--dpi-desync-fake-quic=quic_initial_www_google_com.bin",
    ]),
    ("Режим 3: Агрессивный", &[
        "--wf-tcp=80,443", "--wf-udp=443", "--filter-tcp=443", "--hostlist=my-list.txt",
        "--dpi-desync=multisplit", "--dpi-desync-split-seqovl=652", "--dpi-desync-split-pos=2",
        "--dpi-desync-split-seqovl-pattern=tls_clienthello_www_google_com.bin", "--new",
        "--filter-udp=443", "--hostlist=my-list.txt", "--dpi-desync=fake",
        "--dpi-desync-repeats=10", "--dpi-desync-fake-quic=quic_initial_www_google_com.bin",
    ]),
    ("Режим 4: Telegram (Обход + Звонки)", &[
        "--wf-tcp=80,443,5222", "--wf-udp=443,3478,50000-50100",
        "--filter-tcp=443,5222", "--hostlist=my-list.txt", "--ipset=ipset-telegram.txt",
        "--dpi-desync=fake,split2", "--dpi-desync-autottl=2", "--dpi-desync-fooling=badseq",
        "--dpi-desync-fake-tls=tls_clienthello_www_google_com.bin", "--new",
        "--filter-udp=443", "--hostlist=my-list.txt", "--ipset=ipset-telegram.txt",
        "--dpi-desync=fake", "--dpi-desync-repeats=6", "--dpi-desync-fake-quic=quic_initial_www_google_com.bin",
    ]),
];

fn check_single_instance() -> SingleInstance {
    let instance = SingleInstance::new("MyZapretLauncher_Unique_ID").unwrap();
    if !instance.is_single() {
        std::process::exit(0);
    }
    instance
}

fn ensure_admin() {
    if !unsafe { IsUserAnAdmin().as_bool() } {
        if let Ok(exe) = std::env::current_exe() {
            let exe_wide: Vec<u16> = format!("{}\0", exe.display()).encode_utf16().collect();
            let runas_wide: Vec<u16> = "runas\0".encode_utf16().collect();
            unsafe {
                let _ = ShellExecuteW(
                    HWND(0),
                    PCWSTR(runas_wide.as_ptr()),
                    PCWSTR(exe_wide.as_ptr()),
                    PCWSTR(std::ptr::null()),
                    PCWSTR(std::ptr::null()),
                    SW_SHOWNORMAL,
                );
            }
        }
        std::process::exit(0);
    }
}

fn is_process_running(name: &str) -> bool {
    let output = Command::new("tasklist").arg("/FI").arg(format!("IMAGENAME eq {}", name)).creation_flags(CREATE_NO_WINDOW).output();
    match output {
        Ok(out) => out.stdout.windows(name.len()).any(|w| w == name.as_bytes()),
        Err(_) => false,
    }
}

fn kill_process(name: &str) {
    let _ = Command::new("taskkill").args(["/f", "/im", name]).creation_flags(CREATE_NO_WINDOW).output();
}

fn is_proxy_enabled() -> bool {
    let hkcu = RegKey::predef(HKEY_CURRENT_USER);
    if let Ok(key) = hkcu.open_subkey(r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") {
        let val: Result<u32, _> = key.get_value("ProxyEnable");
        val.unwrap_or(0) == 1
    } else { false }
}

fn set_windows_proxy(enable: bool, server: &str) {
    let hkcu = RegKey::predef(HKEY_CURRENT_USER);
    if let Ok((key, _)) = hkcu.create_subkey(r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") {
        let _ = key.set_value("ProxyEnable", &(if enable { 1u32 } else { 0u32 }));
        if enable { let _ = key.set_value("ProxyServer", &server); }
        unsafe {
            let _ = InternetSetOptionW(None, INTERNET_OPTION_SETTINGS_CHANGED, None, 0);
            let _ = InternetSetOptionW(None, INTERNET_OPTION_REFRESH, None, 0);
        }
    }
}

fn is_autostart_enabled() -> bool {
    let hkcu = RegKey::predef(HKEY_CURRENT_USER);
    if let Ok(key) = hkcu.open_subkey(r"Software\Microsoft\Windows\CurrentVersion\Run") {
        let val: Result<String, _> = key.get_value("MyZapretLauncher");
        val.is_ok()
    } else { false }
}

fn toggle_autostart(enable: bool) {
    let hkcu = RegKey::predef(HKEY_CURRENT_USER);
    if let Ok(key) = hkcu.open_subkey_with_flags(r"Software\Microsoft\Windows\CurrentVersion\Run", KEY_ALL_ACCESS) {
        if enable {
            if let Ok(exe) = std::env::current_exe() {
                let _ = key.set_value("MyZapretLauncher", &format!("\"{}\"", exe.display()));
            }
        } else {
            let _ = key.delete_value("MyZapretLauncher");
        }
    }
}

struct LauncherApp {
    base_dir: PathBuf,
    strategy_idx: usize,
    proxy_input: String,
    new_site: String,
    sites: Vec<String>,
    autostart: bool,
    status_zapret: bool,
    status_proxy: bool,
    status_tg: bool,
    last_check: Instant,
    error_msg: Option<String>,
    logs: Vec<String>,
    log_rx: Option<Receiver<String>>,
    _tray_icon: Option<TrayIcon>,
    zapret_child: Option<std::process::Child>,
}

impl LauncherApp {
    fn new(base_dir: PathBuf) -> Self {
        let pixel_data = vec![255u8, 0, 0, 255].repeat(16 * 16);
        let icon = Icon::from_rgba(pixel_data, 16, 16).unwrap();
        let tray = TrayIconBuilder::new().with_tooltip("Zapret Launcher").with_icon(icon).build().ok();

        let mut app = Self {
            base_dir: base_dir.clone(),
            strategy_idx: 3,
            proxy_input: String::new(),
            new_site: String::new(),
            sites: Vec::new(),
            autostart: is_autostart_enabled(),
            status_zapret: false,
            status_proxy: false,
            status_tg: false,
            last_check: Instant::now() - Duration::from_secs(10),
            error_msg: None,
            logs: Vec::new(),
            log_rx: None,
            _tray_icon: tray,
            zapret_child: None,
        };
        if let Ok(content) = fs::read_to_string(base_dir.join("proxy.txt")) { app.proxy_input = content.trim().to_string(); }
        app.ensure_telegram_domains(&base_dir.join("my-list.txt"));
        app.load_sites(&base_dir.join("my-list.txt"));
        app
    }

    fn ensure_telegram_domains(&self, list_path: &PathBuf) {
        let tg = ["t.me", "telegram.org", "web.telegram.org", "telegram.me"];
        let mut current = Vec::new();
        if let Ok(c) = fs::read_to_string(list_path) { current = c.lines().map(|s| s.trim().to_lowercase()).filter(|s| !s.is_empty()).collect(); }
        let missing: Vec<&str> = tg.iter().filter(|d| !current.contains(&d.to_string())).copied().collect();
        if !missing.is_empty() {
            let mut c = if current.is_empty() { String::new() } else { "\n".to_string() };
            c.push_str(&missing.join("\n"));
            c.push('\n');
            let _ = fs::OpenOptions::new().append(true).create(true).open(list_path).and_then(|mut f| { use std::io::Write; f.write_all(c.as_bytes()) });
        }
    }

    fn load_sites(&mut self, path: &PathBuf) {
        if let Ok(c) = fs::read_to_string(path) { self.sites = c.lines().map(|s| s.trim().to_string()).filter(|s| !s.is_empty()).collect(); }
        else { self.sites.clear(); }
    }

    fn save_sites(&self, path: &PathBuf) { let _ = fs::write(path, self.sites.join("\n") + "\n"); }
    
    fn start_zapret(&mut self) {
        let winws = self.base_dir.join("winws.exe");
        if !winws.exists() { self.error_msg = Some("Файл winws.exe не найден!".to_string()); return; }
        if is_proxy_enabled() { self.disable_proxy(); }
        self.stop_zapret();
        std::thread::sleep(Duration::from_millis(200));
        
        let mut child = Command::new(&winws)
            .args(STRATEGIES[self.strategy_idx].1)
            .current_dir(&self.base_dir)
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .creation_flags(CREATE_NO_WINDOW)
            .spawn()
            .expect("Не удалось запустить winws");

        let (tx, rx) = mpsc::channel();
        self.log_rx = Some(rx);
        self.logs.clear();

        if let Some(stdout) = child.stdout.take() {
            let tx = tx.clone();
            std::thread::spawn(move || {
                let reader = BufReader::new(stdout);
                for line in reader.lines().flatten() { let _ = tx.send(line); }
            });
        }
        if let Some(stderr) = child.stderr.take() {
            let tx = tx.clone();
            std::thread::spawn(move || {
                let reader = BufReader::new(stderr);
                for line in reader.lines().flatten() { let _ = tx.send(line); }
            });
        }

        self.zapret_child = Some(child);
        self.status_zapret = true;
        self.error_msg = None;
    }

    fn stop_zapret(&mut self) {
        if let Some(mut child) = self.zapret_child.take() {
            let _ = child.kill();
        }
        kill_process("winws.exe");
        self.status_zapret = false;
        self.log_rx = None;
    }

    fn start_tg_proxy(&mut self) {
        let tg = self.base_dir.join("TgWsProxy.exe");
        if !tg.exists() { self.error_msg = Some("Файл TgWsProxy.exe не найден!".to_string()); return; }
        self.stop_tg_proxy();
        let _ = Command::new(&tg).current_dir(&self.base_dir).creation_flags(CREATE_NO_WINDOW).spawn();
        self.status_tg = true;
        self.error_msg = None;
    }

    fn stop_tg_proxy(&mut self) {
        kill_process("TgWsProxy.exe");
        self.status_tg = false;
    }

    fn enable_proxy(&mut self) {
        let addr = self.proxy_input.trim().to_string();
        if !addr.contains(':') { self.error_msg = Some("Введи IP:ПОРТ".to_string()); return; }
        self.stop_zapret();
        let _ = fs::write(self.base_dir.join("proxy.txt"), &addr);
        set_windows_proxy(true, &addr);
        self.status_proxy = true;
        self.error_msg = None;
    }

    fn disable_proxy(&mut self) {
        set_windows_proxy(false, "");
        self.status_proxy = false;
    }

    fn add_site(&mut self) {
        let raw = self.new_site.trim().to_lowercase();
        if raw.is_empty() { return; }
        let domain = raw.replace("https://", "").replace("http://", "");
        let domain = domain.split('/').next().unwrap_or("").to_string();
        if !self.sites.contains(&domain) {
            self.sites.push(domain);
            self.save_sites(&self.base_dir.join("my-list.txt"));
            if self.status_zapret { self.start_zapret(); }
        }
        self.new_site.clear();
    }

    fn remove_selected_site(&mut self, index: usize) {
        if index < self.sites.len() {
            self.sites.remove(index);
            self.save_sites(&self.base_dir.join("my-list.txt"));
            if self.status_zapret { self.start_zapret(); }
        }
    }
}

impl eframe::App for LauncherApp {
    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        if let Ok(event) = tray_icon::TrayIconEvent::receiver().try_recv() {
            if let tray_icon::TrayIconEvent::Click { button: tray_icon::MouseButton::Left, .. } = event {
                ctx.send_viewport_cmd(egui::ViewportCommand::Visible(true));
                ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
            }
        }

        if ctx.input(|i| i.viewport().close_requested()) {
            ctx.send_viewport_cmd(egui::ViewportCommand::CancelClose);
            ctx.send_viewport_cmd(egui::ViewportCommand::Visible(false));
        }

        if let Some(rx) = &self.log_rx {
            while let Ok(line) = rx.try_recv() {
                self.logs.push(line);
                if self.logs.len() > 200 { self.logs.remove(0); }
            }
        }

        if self.last_check.elapsed() >= Duration::from_secs(2) {
            if let Some(child) = &mut self.zapret_child {
                if let Ok(None) = child.try_wait() {
                    self.status_zapret = true;
                } else {
                    self.status_zapret = false;
                    self.zapret_child = None;
                }
            } else {
                self.status_zapret = false;
            }
            self.status_tg = is_process_running("TgWsProxy.exe");
            self.status_proxy = is_proxy_enabled();
            self.last_check = Instant::now();
        }
        ctx.request_repaint_after(Duration::from_millis(500));

        let mut btn_start_zapret = false;
        let mut btn_stop_zapret = false;
        let mut btn_start_tg = false;
        let mut btn_stop_tg = false;
        let mut btn_enable_proxy = false;
        let mut btn_disable_proxy = false;
        let mut btn_add_site = false;
        let mut site_to_remove = None;

        egui::CentralPanel::default().show(ctx, |ui| {
            ui.vertical_centered(|ui| {
                ui.add_space(10.0);
                ui.heading(egui::RichText::new("⚡ MY ZAPRET & PROXY").size(22.0).strong());
                ui.add_space(10.0);
            });

            ui.group(|ui| {
                ui.vertical_centered(|ui| {
                    ui.label(egui::RichText::new(format!("● ZAPRET: {}", if self.status_zapret { "РАБОТАЕТ" } else { "ВЫКЛЮЧЕН" }))
                        .color(if self.status_zapret { egui::Color32::LIGHT_GREEN } else { egui::Color32::LIGHT_RED }));
                    egui::ComboBox::from_id_source("strategy")
                        .selected_text(STRATEGIES[self.strategy_idx].0)
                        .width(400.0)
                        .show_ui(ui, |ui| {
                            for (i, (name, _)) in STRATEGIES.iter().enumerate() { ui.selectable_value(&mut self.strategy_idx, i, *name); }
                        });
                    ui.horizontal(|ui| {
                        if ui.add_sized([150.0, 30.0], egui::Button::new("▶ ВКЛ ZAPRET")).clicked() { btn_start_zapret = true; }
                        if ui.add_sized([150.0, 30.0], egui::Button::new("⏹ ВЫКЛ ZAPRET")).clicked() { btn_stop_zapret = true; }
                    });
                });
            });

            ui.add_space(5.0);

            ui.group(|ui| {
                ui.vertical_centered(|ui| {
                    ui.label(egui::RichText::new(format!("● СИСТЕМНЫЙ ПРОКСИ: {}", if self.status_proxy { "ВКЛЮЧЕН" } else { "ВЫКЛЮЧЕН" }))
                        .color(if self.status_proxy { egui::Color32::LIGHT_BLUE } else { egui::Color32::LIGHT_RED }));
                    ui.horizontal(|ui| {
                        ui.add_sized([200.0, 25.0], egui::TextEdit::singleline(&mut self.proxy_input).hint_text("IP:ПОРТ"));
                        if ui.button("🌐 ВКЛ").clicked() { btn_enable_proxy = true; }
                        if ui.button("✖ ВЫКЛ").clicked() { btn_disable_proxy = true; }
                    });
                });
            });

            ui.add_space(5.0);

            ui.group(|ui| {
                ui.vertical_centered(|ui| {
                    ui.label(egui::RichText::new(format!("● TG PROXY: {}", if self.status_tg { "РАБОТАЕТ" } else { "ВЫКЛЮЧЕН" }))
                        .color(if self.status_tg { egui::Color32::LIGHT_BLUE } else { egui::Color32::LIGHT_RED }));
                    ui.horizontal(|ui| {
                        if ui.add_sized([150.0, 30.0], egui::Button::new("✈ ВКЛ TG PROXY")).clicked() { btn_start_tg = true; }
                        if ui.add_sized([150.0, 30.0], egui::Button::new("✖ ВЫКЛ TG PROXY")).clicked() { btn_stop_tg = true; }
                    });
                });
            });

            ui.add_space(5.0);

            ui.group(|ui| {
                ui.vertical_centered(|ui| {
                    ui.label("📝 СПИСОК САЙТОВ (my-list.txt)");
                    ui.horizontal(|ui| {
                        let response = ui.add_sized([200.0, 25.0], egui::TextEdit::singleline(&mut self.new_site).hint_text("example.com"));
                        if response.lost_focus() && ui.input(|i| i.key_pressed(egui::Key::Enter)) { btn_add_site = true; }
                        if ui.button("+ Добавить").clicked() { btn_add_site = true; }
                    });
                    ui.add_space(5.0);
                    egui::ScrollArea::vertical().max_height(100.0).show(ui, |ui| {
                        for (i, site) in self.sites.iter().enumerate() {
                            ui.horizontal(|ui| {
                                ui.label(site);
                                if ui.small_button("❌").clicked() { site_to_remove = Some(i); }
                            });
                        }
                    });
                });
            });

            ui.group(|ui| {
                ui.label("📋 ЛОГИ WINWS.EXE");
                egui::ScrollArea::vertical().max_height(100.0).stick_to_bottom(true).show(ui, |ui| {
                    for log in &self.logs {
                        ui.label(egui::RichText::new(log).monospace().size(10.0).color(egui::Color32::GRAY));
                    }
                });
            });

            ui.add_space(5.0);

            ui.vertical_centered(|ui| {
                let mut autostart = self.autostart;
                if ui.checkbox(&mut autostart, "🚀 Запускать при старте Windows").changed() {
                    self.autostart = autostart;
                    toggle_autostart(autostart);
                }
            });

            if let Some(err) = &self.error_msg {
                ui.add_space(10.0);
                ui.colored_label(egui::Color32::RED, err);
            }
        });

        if btn_start_zapret { self.start_zapret(); }
        if btn_stop_zapret { self.stop_zapret(); }
        if btn_start_tg { self.start_tg_proxy(); }
        if btn_stop_tg { self.stop_tg_proxy(); }
        if btn_enable_proxy { self.enable_proxy(); }
        if btn_disable_proxy { self.disable_proxy(); }
        if btn_add_site { self.add_site(); }
        if let Some(i) = site_to_remove { self.remove_selected_site(i); }
    }
}

fn main() -> eframe::Result<()> {
    let _instance_guard = check_single_instance(); // Держим в памяти, чтобы замок не снялся
    ensure_admin();
    let base_dir = std::env::current_exe().unwrap().parent().unwrap().to_path_buf();
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_inner_size([450.0, 850.0])
            .with_resizable(false)
            .with_title("My Zapret + Proxy Launcher (Rust)"),
        ..Default::default()
    };
    eframe::run_native(
        "Zapret Launcher",
        options,
        Box::new(|cc| {
            cc.egui_ctx.set_visuals(egui::Visuals::dark());
            Box::new(LauncherApp::new(base_dir))
        }),
    )
}