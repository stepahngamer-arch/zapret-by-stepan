#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif

#include <windows.h>
#include <wininet.h>
#include <shellapi.h>
#include <shlobj.h>
#include <tlhelp32.h>
#include <algorithm>
#include <atomic>
#include <cctype>
#include <cmath>
#include <deque>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#ifndef DWMWA_USE_IMMERSIVE_DARK_MODE
#define DWMWA_USE_IMMERSIVE_DARK_MODE 20
#endif

namespace fs = std::filesystem;

struct Strategy {
    const wchar_t* name;
    const wchar_t* args;
    bool needsTelegramIpset;
};

static const Strategy STRATEGIES[] = {
    {
        L"Mode 1: Standard (YouTube + Sites)",
        L"--wf-tcp=80,443 --wf-udp=443 --filter-tcp=80 --hostlist=my-list.txt "
        L"--dpi-desync=fake,split2 --dpi-desync-autottl=2 --dpi-desync-fooling=badseq "
        L"--dpi-desync-cutoff=n3 --new "
        L"--filter-tcp=443 --hostlist=my-list.txt --dpi-desync=fake,multisplit "
        L"--dpi-desync-split-pos=1,midsld --dpi-desync-autottl=2 --dpi-desync-fooling=badseq "
        L"--dpi-desync-fake-tls=tls_clienthello_www_google_com.bin --dpi-desync-cutoff=n3 --new "
        L"--filter-udp=443 --hostlist=my-list.txt --dpi-desync=fake "
        L"--dpi-desync-repeats=6 --dpi-desync-fake-quic=quic_initial_www_google_com.bin "
        L"--dpi-desync-cutoff=n3",
        false
    },
    {
        L"Mode 2: Boosted (Twitter / X / Cloudflare)",
        L"--wf-tcp=80,443 --wf-udp=443 --filter-tcp=80 --hostlist=my-list.txt "
        L"--dpi-desync=fake,disorder2 --dpi-desync-autottl=2 --dpi-desync-fooling=md5sig "
        L"--dpi-desync-cutoff=n3 --new "
        L"--filter-tcp=443 --hostlist=my-list.txt --dpi-desync=fake,disorder2 "
        L"--dpi-desync-split-pos=2 --dpi-desync-autottl=2 --dpi-desync-fooling=md5sig,badseq "
        L"--dpi-desync-repeats=6 --dpi-desync-fake-tls=tls_clienthello_www_google_com.bin "
        L"--dpi-desync-cutoff=n3 --new "
        L"--filter-udp=443 --hostlist=my-list.txt --dpi-desync=fake "
        L"--dpi-desync-repeats=8 --dpi-desync-fake-quic=quic_initial_www_google_com.bin "
        L"--dpi-desync-cutoff=n3",
        false
    },
    {
        L"Mode 3: Aggressive",
        L"--wf-tcp=80,443 --wf-udp=443 --filter-tcp=443 --hostlist=my-list.txt "
        L"--dpi-desync=multisplit --dpi-desync-split-seqovl=652 --dpi-desync-split-pos=2 "
        L"--dpi-desync-split-seqovl-pattern=tls_clienthello_www_google_com.bin "
        L"--dpi-desync-cutoff=n3 --new "
        L"--filter-udp=443 --hostlist=my-list.txt --dpi-desync=fake "
        L"--dpi-desync-repeats=10 --dpi-desync-fake-quic=quic_initial_www_google_com.bin "
        L"--dpi-desync-cutoff=n3",
        false
    },
    {
        L"Mode 4: Telegram (Bypass + Calls)",
        L"--wf-tcp=80,443,5222 --wf-udp=443,3478,50000-50100 "
        L"--filter-tcp=443,5222 --ipset=ipset-telegram.txt "
        L"--dpi-desync=fake,split2 --dpi-desync-autottl=2 --dpi-desync-fooling=badseq "
        L"--dpi-desync-fake-tls=tls_clienthello_www_google_com.bin --dpi-desync-cutoff=n3 --new "
        L"--filter-tcp=443 --hostlist=my-list.txt "
        L"--dpi-desync=fake,multisplit --dpi-desync-split-pos=1,midsld "
        L"--dpi-desync-autottl=2 --dpi-desync-fooling=badseq "
        L"--dpi-desync-fake-tls=tls_clienthello_www_google_com.bin --dpi-desync-cutoff=n3 --new "
        L"--filter-udp=443 --hostlist=my-list.txt --dpi-desync=fake "
        L"--dpi-desync-repeats=6 --dpi-desync-fake-quic=quic_initial_www_google_com.bin "
        L"--dpi-desync-cutoff=n3",
        true
    },
    {
        L"Mode 5: YouTube + Shorts (Fast)",
        L"--wf-tcp=80,443 --wf-udp=443 "
        L"--filter-tcp=443 --hostlist=my-list.txt "
        L"--dpi-desync=multisplit --dpi-desync-split-seqovl=681 "
        L"--dpi-desync-split-pos=1,sniext+1 "
        L"--dpi-desync-split-seqovl-pattern=tls_clienthello_www_google_com.bin "
        L"--dpi-desync-cutoff=n2 --new "
        L"--filter-udp=443 --hostlist=my-list.txt "
        L"--dpi-desync=fake --dpi-desync-repeats=11 "
        L"--dpi-desync-fake-quic=quic_initial_www_google_com.bin "
        L"--dpi-desync-cutoff=n2",
        false
    }
};

enum CtrlId {
    ID_LBL_TITLE = 100,
    ID_LBL_ZAPRET,
    ID_CMB_STRATEGY,
    ID_BTN_ZAPRET_ON,
    ID_BTN_ZAPRET_OFF,
    ID_LBL_PROXY,
    ID_EDIT_PROXY,
    ID_BTN_PROXY_ON,
    ID_BTN_PROXY_OFF,
    ID_LBL_TG,
    ID_BTN_TG_ON,
    ID_BTN_TG_OFF,
    ID_LBL_SITES_HDR,
    ID_EDIT_SITE,
    ID_BTN_ADD_SITE,
    ID_BTN_OPEN_LIST,
    ID_LIST_SITES,
    ID_BTN_DEL_SITE,
    ID_LBL_LOGS_HDR,
    ID_EDIT_LOGS,
    ID_CHK_AUTOSTART,
    ID_LBL_ERROR,
    ID_TIMER_STATUS = 1,
    ID_TRAY_OPEN = 201,
    ID_TRAY_EXIT = 202
};

static constexpr UINT WM_TRAYICON = WM_APP + 1;
static constexpr UINT WM_APPEND_LOG = WM_APP + 2;

static const COLORREF COL_BG      = RGB(27, 27, 27);
static const COLORREF COL_CARD    = RGB(36, 36, 36);
static const COLORREF COL_INPUT   = RGB(22, 22, 22);
static const COLORREF COL_SEL     = RGB(52, 76, 108);
static const COLORREF COL_BORDER  = RGB(62, 62, 62);
static const COLORREF COL_TEXT    = RGB(228, 228, 228);
static const COLORREF COL_MUTED   = RGB(155, 155, 155);
static const COLORREF COL_GREEN   = RGB(130, 225, 145);
static const COLORREF COL_BLUE    = RGB(135, 195, 250);
static const COLORREF COL_RED     = RGB(240, 125, 125);

static HWND gWnd = nullptr;
static HWND gLogEdit = nullptr;
static HWND gSiteList = nullptr;
static HBRUSH gBgBrush = nullptr;
static HBRUSH gCardBrush = nullptr;
static HBRUSH gInputBrush = nullptr;
static HBRUSH gSelBrush = nullptr;
static HFONT gTitleFont = nullptr;
static HFONT gUiFont = nullptr;
static HFONT gBoldFont = nullptr;
static HFONT gMonoFont = nullptr;
static NOTIFYICONDATAW gTray{};
static float gDpiScale = 1.0f;

static PROCESS_INFORMATION gZapretProc{};
static HANDLE gLogReadPipe = nullptr;
static std::thread gLogThread;
static std::mutex gLogMutex;
static std::deque<std::wstring> gLogQueue;
static std::atomic<bool> gLogPosted{false};
static std::atomic<bool> gZapretRunning{false};
static bool gProxyOn = false;
static bool gTgOn = false;
static std::vector<std::string> gSites;

static int S(int px) { return static_cast<int>(std::lround(px * gDpiScale)); }

static void EnablePerMonitorDpi() {
    if (HMODULE user32 = GetModuleHandleW(L"user32.dll")) {
        using SetCtxFn = BOOL(WINAPI*)(HANDLE);
        if (auto fn = reinterpret_cast<SetCtxFn>(GetProcAddress(user32, "SetProcessDpiAwarenessContext"))) {
            fn(reinterpret_cast<HANDLE>(-4));
        }
    }
}

static float QueryWindowDpiScale(HWND hwnd) {
    if (HMODULE user32 = GetModuleHandleW(L"user32.dll")) {
        using GetDpiFn = UINT(WINAPI*)(HWND);
        if (auto fn = reinterpret_cast<GetDpiFn>(GetProcAddress(user32, "GetDpiForWindow"))) {
            UINT dpi = fn(hwnd);
            if (dpi > 0) return static_cast<float>(dpi) / 96.0f;
        }
    }
    HDC hdc = GetDC(hwnd);
    int dpi = hdc ? GetDeviceCaps(hdc, LOGPIXELSY) : 96;
    if (hdc) ReleaseDC(hwnd, hdc);
    return dpi > 0 ? static_cast<float>(dpi) / 96.0f : 1.0f;
}

static void ApplyDarkScrollbar(HWND ctrl) {
    if (!ctrl) return;
    if (HMODULE ux = LoadLibraryW(L"uxtheme.dll")) {
        using SetThemeFn = HRESULT(WINAPI*)(HWND, LPCWSTR, LPCWSTR);
        if (auto fn = reinterpret_cast<SetThemeFn>(GetProcAddress(ux, "SetWindowTheme"))) {
            fn(ctrl, L"DarkMode_Explorer", nullptr);
        }
        FreeLibrary(ux);
    }
}

static fs::path GetAppDirPath() {
    wchar_t buf[MAX_PATH]{};
    GetModuleFileNameW(nullptr, buf, MAX_PATH);
    return fs::path(buf).parent_path();
}

static std::string Trim(std::string s) {
    auto ok = [](unsigned char c) { return !std::isspace(c); };
    s.erase(s.begin(), std::find_if(s.begin(), s.end(), ok));
    s.erase(std::find_if(s.rbegin(), s.rend(), ok).base(), s.end());
    return s;
}

static std::string ToLowerAscii(std::string s) {
    std::transform(s.begin(), s.end(), s.begin(), [](unsigned char c) {
        return static_cast<char>(std::tolower(c));
    });
    return s;
}

static std::string NormalizeDomain(std::string d) {
    d = ToLowerAscii(Trim(std::move(d)));
    for (const char* pfx : {"https://", "http://"}) {
        std::string p(pfx);
        if (d.rfind(p, 0) == 0) d.erase(0, p.size());
    }
    size_t cut = d.find_first_of("/?#:");
    if (cut != std::string::npos) d.erase(cut);
    d.erase(std::remove_if(d.begin(), d.end(), [](unsigned char c) {
        return std::isspace(c) != 0;
    }), d.end());
    if (d.rfind("www.", 0) == 0) d.erase(0, 4);
    if (d.empty() || d.front() == '.' || d.back() == '.' || d.find('.') == std::string::npos) return "";
    return d;
}

static std::wstring Utf8ToWide(const char* data, int len) {
    if (len <= 0) return L"";
    int wlen = MultiByteToWideChar(CP_UTF8, 0, data, len, nullptr, 0);
    UINT cp = CP_UTF8;
    if (wlen <= 0) {
        cp = CP_ACP;
        wlen = MultiByteToWideChar(cp, 0, data, len, nullptr, 0);
    }
    std::wstring out(wlen, L'\0');
    MultiByteToWideChar(cp, 0, data, len, &out[0], wlen);
    return out;
}

static std::string WideToUtf8(const std::wstring& w) {
    if (w.empty()) return "";
    int len = WideCharToMultiByte(CP_UTF8, 0, w.c_str(), static_cast<int>(w.size()), nullptr, 0, nullptr, nullptr);
    std::string out(len, '\0');
    WideCharToMultiByte(CP_UTF8, 0, w.c_str(), static_cast<int>(w.size()), &out[0], len, nullptr, nullptr);
    return out;
}

static bool FileExistsPath(const fs::path& path) {
    std::error_code ec;
    return fs::is_regular_file(path, ec);
}

static void EnsureAdmin() {
    if (!IsUserAnAdmin()) {
        wchar_t exe[MAX_PATH]{};
        GetModuleFileNameW(nullptr, exe, MAX_PATH);
        ShellExecuteW(nullptr, L"runas", exe, nullptr, nullptr, SW_SHOWNORMAL);
        ExitProcess(0);
    }
}

static bool IsProcessRunning(const wchar_t* exeName) {
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snap == INVALID_HANDLE_VALUE) return false;
    PROCESSENTRY32W pe{sizeof(pe)};
    bool found = false;
    if (Process32FirstW(snap, &pe)) {
        do {
            if (_wcsicmp(pe.szExeFile, exeName) == 0) { found = true; break; }
        } while (Process32NextW(snap, &pe));
    }
    CloseHandle(snap);
    return found;
}

static void KillByName(const wchar_t* exeName) {
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snap == INVALID_HANDLE_VALUE) return;
    PROCESSENTRY32W pe{sizeof(pe)};
    if (Process32FirstW(snap, &pe)) {
        do {
            if (_wcsicmp(pe.szExeFile, exeName) == 0) {
                HANDLE h = OpenProcess(PROCESS_TERMINATE, FALSE, pe.th32ProcessID);
                if (h) { TerminateProcess(h, 0); CloseHandle(h); }
            }
        } while (Process32NextW(snap, &pe));
    }
    CloseHandle(snap);
}

static bool IsProxyEnabled() {
    HKEY key = nullptr;
    if (RegOpenKeyExW(HKEY_CURRENT_USER,
        L"Software\\Microsoft\\Windows\\CurrentVersion\\Internet Settings",
        0, KEY_READ, &key) != ERROR_SUCCESS) return false;
    DWORD val = 0, sz = sizeof(val);
    bool on = (RegQueryValueExW(key, L"ProxyEnable", nullptr, nullptr,
        reinterpret_cast<BYTE*>(&val), &sz) == ERROR_SUCCESS && val == 1);
    RegCloseKey(key);
    return on;
}

static void SetWindowsProxy(bool enable, const std::wstring& server) {
    HKEY key = nullptr;
    if (RegCreateKeyExW(HKEY_CURRENT_USER,
        L"Software\\Microsoft\\Windows\\CurrentVersion\\Internet Settings",
        0, nullptr, 0, KEY_SET_VALUE, nullptr, &key, nullptr) != ERROR_SUCCESS) return;
    DWORD en = enable ? 1 : 0;
    RegSetValueExW(key, L"ProxyEnable", 0, REG_DWORD, reinterpret_cast<const BYTE*>(&en), sizeof(en));
    if (enable) {
        RegSetValueExW(key, L"ProxyServer", 0, REG_SZ,
            reinterpret_cast<const BYTE*>(server.c_str()),
            static_cast<DWORD>((server.size() + 1) * sizeof(wchar_t)));
    }
    RegCloseKey(key);
    InternetSetOptionW(nullptr, INTERNET_OPTION_SETTINGS_CHANGED, nullptr, 0);
    InternetSetOptionW(nullptr, INTERNET_OPTION_REFRESH, nullptr, 0);
}

static bool IsAutostartEnabled() {
    HKEY key = nullptr;
    if (RegOpenKeyExW(HKEY_CURRENT_USER,
        L"Software\\Microsoft\\Windows\\CurrentVersion\\Run",
        0, KEY_READ, &key) != ERROR_SUCCESS) return false;
    bool ok = (RegQueryValueExW(key, L"MyZapretLauncher", nullptr, nullptr, nullptr, nullptr) == ERROR_SUCCESS);
    RegCloseKey(key);
    return ok;
}

static void SetAutostart(bool enable) {
    HKEY key = nullptr;
    if (RegOpenKeyExW(HKEY_CURRENT_USER,
        L"Software\\Microsoft\\Windows\\CurrentVersion\\Run",
        0, KEY_SET_VALUE, &key) != ERROR_SUCCESS) return;
    if (enable) {
        wchar_t exe[MAX_PATH]{};
        GetModuleFileNameW(nullptr, exe, MAX_PATH);
        std::wstring cmd = L"\"" + std::wstring(exe) + L"\"";
        RegSetValueExW(key, L"MyZapretLauncher", 0, REG_SZ,
            reinterpret_cast<const BYTE*>(cmd.c_str()),
            static_cast<DWORD>((cmd.size() + 1) * sizeof(wchar_t)));
    } else {
        RegDeleteValueW(key, L"MyZapretLauncher");
    }
    RegCloseKey(key);
}

static int LoadSavedMode() {
    std::ifstream in(GetAppDirPath() / L"mode.txt");
    int idx = 4;
    if (in >> idx) {
        if (idx >= 0 && idx < static_cast<int>(std::size(STRATEGIES))) return idx;
    }
    return 4;
}

static void SaveMode(int idx) {
    std::ofstream out(GetAppDirPath() / L"mode.txt", std::ios::trunc);
    out << idx;
}

static void ClearLogQueue() {
    std::lock_guard<std::mutex> lock(gLogMutex);
    gLogQueue.clear();
    gLogPosted = false;
}

static void PostLog(std::wstring s) {
    if (!gWnd) return;
    {
        std::lock_guard<std::mutex> lock(gLogMutex);
        gLogQueue.push_back(std::move(s));
        if (gLogQueue.size() > 500) gLogQueue.pop_front();
    }
    bool expected = false;
    if (gLogPosted.compare_exchange_strong(expected, true)) {
        if (!PostMessageW(gWnd, WM_APPEND_LOG, 0, 0)) gLogPosted = false;
    }
}

static void SetError(const wchar_t* msg) {
    if (gWnd) SetDlgItemTextW(gWnd, ID_LBL_ERROR, msg);
}

static void UpdateStatusLabels() {
    if (!gWnd) return;
    SetDlgItemTextW(gWnd, ID_LBL_ZAPRET, gZapretRunning ? L"* ZAPRET: RUNNING" : L"* ZAPRET: STOPPED");
    SetDlgItemTextW(gWnd, ID_LBL_PROXY, gProxyOn ? L"* SYSTEM PROXY: ON" : L"* SYSTEM PROXY: OFF");
    SetDlgItemTextW(gWnd, ID_LBL_TG, gTgOn ? L"* TG PROXY: RUNNING" : L"* TG PROXY: STOPPED");
    InvalidateRect(GetDlgItem(gWnd, ID_LBL_ZAPRET), nullptr, TRUE);
    InvalidateRect(GetDlgItem(gWnd, ID_LBL_PROXY), nullptr, TRUE);
    InvalidateRect(GetDlgItem(gWnd, ID_LBL_TG), nullptr, TRUE);
}

static void LoadSites() {
    gSites.clear();
    fs::path path = GetAppDirPath() / L"my-list.txt";
    std::ifstream in(path);
    std::string line;
    while (std::getline(in, line)) {
        line = Trim(line);
        if (!line.empty()) gSites.push_back(line);
    }
    const char* defaults[] = {
        "t.me", "telegram.org", "web.telegram.org", "telegram.me",
        "youtube.com", "youtu.be", "googlevideo.com",
        "ytimg.com", "ggpht.com", "googleapis.com", "youtube-nocookie.com"
    };
    bool changed = false;
    for (const char* d : defaults) {
        auto it = std::find_if(gSites.begin(), gSites.end(), [&](const std::string& s) {
            return ToLowerAscii(s) == d;
        });
        if (it == gSites.end()) { gSites.push_back(d); changed = true; }
    }
    if (changed) {
        std::ofstream out(path, std::ios::trunc);
        for (const auto& s : gSites) out << s << "\n";
    }
}

static void SaveSites() {
    fs::path path = GetAppDirPath() / L"my-list.txt";
    std::ofstream out(path, std::ios::trunc);
    for (const auto& s : gSites) out << s << "\n";
}

static void RefreshSiteList() {
    if (!gSiteList) return;
    SendMessageW(gSiteList, LB_RESETCONTENT, 0, 0);
    for (const auto& s : gSites) {
        std::wstring ws = Utf8ToWide(s.c_str(), static_cast<int>(s.size()));
        SendMessageW(gSiteList, LB_ADDSTRING, 0, reinterpret_cast<LPARAM>(ws.c_str()));
    }
}

static void DisableProxy() {
    SetWindowsProxy(false, L"");
    gProxyOn = false;
    UpdateStatusLabels();
}

static void StopZapret() {
    gZapretRunning = false;
    if (gZapretProc.hProcess) {
        TerminateProcess(gZapretProc.hProcess, 0);
        WaitForSingleObject(gZapretProc.hProcess, 1000);
        CloseHandle(gZapretProc.hProcess);
        gZapretProc.hProcess = nullptr;
    }
    if (gZapretProc.hThread) {
        CloseHandle(gZapretProc.hThread);
        gZapretProc.hThread = nullptr;
    }
    KillByName(L"winws.exe");
    if (gLogReadPipe) {
        CloseHandle(gLogReadPipe);
        gLogReadPipe = nullptr;
    }
    if (gLogThread.joinable()) gLogThread.join();
    ClearLogQueue();
    UpdateStatusLabels();
}

static bool ValidateStrategyFiles(const fs::path& dir, const Strategy& st, std::wstring& errOut) {
    const wchar_t* requiredBins[] = {
        L"tls_clienthello_www_google_com.bin",
        L"quic_initial_www_google_com.bin"
    };
    for (const wchar_t* f : requiredBins) {
        if (!FileExistsPath(dir / f)) {
            errOut = std::wstring(L"Missing file: ") + f;
            return false;
        }
    }
    if (st.needsTelegramIpset && !FileExistsPath(dir / L"ipset-telegram.txt")) {
        errOut = L"Missing file: ipset-telegram.txt";
        return false;
    }
    return true;
}

static void StartZapret() {
    fs::path dir = GetAppDirPath();
    fs::path winws = dir / L"winws.exe";
    if (!FileExistsPath(winws)) {
        SetError(L"winws.exe not found!");
        return;
    }
    int idx = static_cast<int>(SendDlgItemMessageW(gWnd, ID_CMB_STRATEGY, CB_GETCURSEL, 0, 0));
    if (idx < 0 || idx >= static_cast<int>(std::size(STRATEGIES))) idx = 4;

    std::wstring missingErr;
    if (!ValidateStrategyFiles(dir, STRATEGIES[idx], missingErr)) {
        SetError(missingErr.c_str());
        return;
    }

    if (IsProxyEnabled()) DisableProxy();
    StopZapret();
    Sleep(150);
    SaveMode(idx);

    SECURITY_ATTRIBUTES sa{sizeof(sa), nullptr, TRUE};
    HANDLE readPipe = nullptr, writePipe = nullptr;
    if (!CreatePipe(&readPipe, &writePipe, &sa, 0)) {
        SetError(L"Failed to create log pipe");
        return;
    }
    SetHandleInformation(readPipe, HANDLE_FLAG_INHERIT, 0);

    STARTUPINFOW si{};
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdOutput = writePipe;
    si.hStdError = writePipe;

    std::wstring cmd = L"\"" + winws.wstring() + L"\" " + STRATEGIES[idx].args;
    std::wstring dirStr = dir.wstring();
    BOOL ok = CreateProcessW(nullptr, &cmd[0], nullptr, nullptr, TRUE,
        CREATE_NO_WINDOW, nullptr, dirStr.c_str(), &si, &gZapretProc);
    CloseHandle(writePipe);

    if (!ok) {
        CloseHandle(readPipe);
        SetError(L"Failed to start winws.exe");
        return;
    }

    gLogReadPipe = readPipe;
    SetWindowTextW(gLogEdit, L"");
    InvalidateRect(gLogEdit, nullptr, TRUE);
    SetError(L"");
    gZapretRunning = true;
    UpdateStatusLabels();

    gLogThread = std::thread([readPipe]() {
        char buf[1024];
        DWORD n = 0;
        while (gZapretRunning.load() && ReadFile(readPipe, buf, sizeof(buf), &n, nullptr) && n > 0) {
            PostLog(Utf8ToWide(buf, static_cast<int>(n)));
        }
    });
}

static void StartTgProxy() {
    fs::path dir = GetAppDirPath();
    fs::path tg = dir / L"TgWsProxy.exe";
    if (!FileExistsPath(tg)) {
        SetError(L"TgWsProxy.exe not found!");
        return;
    }
    KillByName(L"TgWsProxy.exe");
    STARTUPINFOW si{sizeof(si)};
    PROCESS_INFORMATION pi{};
    std::wstring cmd = L"\"" + tg.wstring() + L"\"";
    std::wstring dirStr = dir.wstring();
    if (CreateProcessW(nullptr, &cmd[0], nullptr, nullptr, FALSE,
        CREATE_NO_WINDOW, nullptr, dirStr.c_str(), &si, &pi)) {
        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
        gTgOn = true;
        SetError(L"");
        UpdateStatusLabels();
    }
}

static void StopTgProxy() {
    KillByName(L"TgWsProxy.exe");
    gTgOn = false;
    UpdateStatusLabels();
}

static void EnableProxy() {
    wchar_t buf[256]{};
    GetDlgItemTextW(gWnd, ID_EDIT_PROXY, buf, 256);
    std::string addr = Trim(WideToUtf8(buf));
    if (addr.find(':') == std::string::npos) {
        SetError(L"Enter IP:PORT");
        return;
    }
    StopZapret();
    std::ofstream out(GetAppDirPath() / L"proxy.txt", std::ios::trunc);
    out << addr;
    SetWindowsProxy(true, Utf8ToWide(addr.c_str(), static_cast<int>(addr.size())));
    gProxyOn = true;
    SetError(L"");
    UpdateStatusLabels();
}

static void DrawCard(HDC hdc, int x, int y, int w, int h) {
    HBRUSH br = CreateSolidBrush(COL_CARD);
    HPEN pen = CreatePen(PS_SOLID, 1, COL_BORDER);
    HGDIOBJ oldBr = SelectObject(hdc, br);
    HGDIOBJ oldPen = SelectObject(hdc, pen);
    RoundRect(hdc, S(x), S(y), S(x + w), S(y + h), S(10), S(10));
    SelectObject(hdc, oldBr);
    SelectObject(hdc, oldPen);
    DeleteObject(br);
    DeleteObject(pen);
}

static void DrawStyledComboItem(const DRAWITEMSTRUCT* dis) {
    HDC hdc = dis->hDC;
    bool selected = (dis->itemState & ODS_SELECTED) && !(dis->itemState & ODS_COMBOBOXEDIT);
    FillRect(hdc, &dis->rcItem, selected ? gSelBrush : gInputBrush);
    if (dis->itemID != static_cast<UINT>(-1) && dis->itemID < std::size(STRATEGIES)) {
        SetBkMode(hdc, TRANSPARENT);
        SetTextColor(hdc, COL_TEXT);
        SelectObject(hdc, gUiFont);
        RECT rc = dis->rcItem;
        rc.left += S(8);
        rc.right -= S(8);
        DrawTextW(hdc, STRATEGIES[dis->itemID].name, -1, &rc, DT_LEFT | DT_VCENTER | DT_SINGLELINE);
    }
}

static void DrawStyledButton(const DRAWITEMSTRUCT* dis) {
    COLORREF bg = RGB(52, 52, 56);
    COLORREF border = RGB(82, 82, 88);
    switch (dis->CtlID) {
    case ID_BTN_ZAPRET_ON:  bg = RGB(38, 92, 52);  border = RGB(74, 160, 92);  break;
    case ID_BTN_ZAPRET_OFF: bg = RGB(96, 42, 42);  border = RGB(165, 76, 76);  break;
    case ID_BTN_PROXY_ON:
    case ID_BTN_TG_ON:      bg = RGB(36, 72, 112); border = RGB(78, 138, 200); break;
    default: break;
    }
    if (dis->itemState & ODS_SELECTED) {
        bg = RGB(GetRValue(bg) + 18, GetGValue(bg) + 18, GetBValue(bg) + 18);
    }
    HDC hdc = dis->hDC;
    FillRect(hdc, &dis->rcItem, gCardBrush);
    HBRUSH br = CreateSolidBrush(bg);
    HPEN pen = CreatePen(PS_SOLID, 1, border);
    HGDIOBJ oldBr = SelectObject(hdc, br);
    HGDIOBJ oldPen = SelectObject(hdc, pen);
    RoundRect(hdc, dis->rcItem.left, dis->rcItem.top, dis->rcItem.right, dis->rcItem.bottom, S(7), S(7));
    SelectObject(hdc, oldBr);
    SelectObject(hdc, oldPen);
    DeleteObject(br);
    DeleteObject(pen);
    wchar_t text[128]{};
    GetWindowTextW(dis->hwndItem, text, 128);
    SetBkMode(hdc, TRANSPARENT);
    SetTextColor(hdc, COL_TEXT);
    SelectObject(hdc, gBoldFont);
    RECT rc = dis->rcItem;
    DrawTextW(hdc, text, -1, &rc, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
}

static BOOL CALLBACK SetFontProc(HWND child, LPARAM font) {
    SendMessageW(child, WM_SETFONT, static_cast<WPARAM>(font), TRUE);
    return TRUE;
}

static void RestoreFromTray(HWND hwnd) {
    ShowWindow(hwnd, SW_SHOW);
    ShowWindow(hwnd, SW_RESTORE);
    SetForegroundWindow(hwnd);
}

static LRESULT CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
    case WM_CREATE: {
        gWnd = hwnd;
        gDpiScale = QueryWindowDpiScale(hwnd);
        RECT desired{0, 0, S(448), S(684)};
        DWORD style = static_cast<DWORD>(GetWindowLongPtrW(hwnd, GWL_STYLE));
        AdjustWindowRect(&desired, style, FALSE);
        SetWindowPos(hwnd, nullptr, 0, 0,
            desired.right - desired.left, desired.bottom - desired.top,
            SWP_NOMOVE | SWP_NOZORDER);
        if (HMODULE dwm = LoadLibraryW(L"dwmapi.dll")) {
            using DwmSetAttrFn = HRESULT(WINAPI*)(HWND, DWORD, LPCVOID, DWORD);
            if (auto fn = reinterpret_cast<DwmSetAttrFn>(GetProcAddress(dwm, "DwmSetWindowAttribute"))) {
                BOOL dark = TRUE;
                fn(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, &dark, sizeof(dark));
            }
            FreeLibrary(dwm);
        }
        gBgBrush = CreateSolidBrush(COL_BG);
        gCardBrush = CreateSolidBrush(COL_CARD);
        gInputBrush = CreateSolidBrush(COL_INPUT);
        gSelBrush = CreateSolidBrush(COL_SEL);

        CreateWindowW(L"STATIC", L"MY ZAPRET & PROXY", WS_CHILD | WS_VISIBLE | SS_CENTER,
            S(14), S(14), S(420), S(30), hwnd, (HMENU)ID_LBL_TITLE, nullptr, nullptr);
        CreateWindowW(L"STATIC", L"* ZAPRET: STOPPED",
            WS_CHILD | WS_VISIBLE | SS_CENTER,
            S(26), S(62), S(396), S(18), hwnd, (HMENU)ID_LBL_ZAPRET, nullptr, nullptr);
        HWND cmb = CreateWindowW(L"COMBOBOX", L"",
            WS_CHILD | WS_VISIBLE | CBS_DROPDOWNLIST | CBS_OWNERDRAWFIXED | CBS_HASSTRINGS,
            S(26), S(85), S(396), S(180), hwnd, (HMENU)ID_CMB_STRATEGY, nullptr, nullptr);
        SendMessageW(cmb, CB_SETITEMHEIGHT, static_cast<WPARAM>(-1), S(22));
        SendMessageW(cmb, CB_SETITEMHEIGHT, 0, S(22));
        for (const auto& s : STRATEGIES) {
            SendMessageW(cmb, CB_ADDSTRING, 0, reinterpret_cast<LPARAM>(s.name));
        }
        SendMessageW(cmb, CB_SETCURSEL, LoadSavedMode(), 0);
        CreateWindowW(L"BUTTON", L"START ZAPRET", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
            S(26), S(118), S(192), S(30), hwnd, (HMENU)ID_BTN_ZAPRET_ON, nullptr, nullptr);
        CreateWindowW(L"BUTTON", L"STOP ZAPRET", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
            S(230), S(118), S(192), S(30), hwnd, (HMENU)ID_BTN_ZAPRET_OFF, nullptr, nullptr);

        CreateWindowW(L"STATIC", L"* SYSTEM PROXY: OFF",
            WS_CHILD | WS_VISIBLE | SS_CENTER,
            S(26), S(174), S(396), S(18), hwnd, (HMENU)ID_LBL_PROXY, nullptr, nullptr);
        CreateWindowW(L"EDIT", L"", WS_CHILD | WS_VISIBLE | WS_BORDER | ES_AUTOHSCROLL,
            S(26), S(198), S(224), S(26), hwnd, (HMENU)ID_EDIT_PROXY, nullptr, nullptr);
        CreateWindowW(L"BUTTON", L"ON", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
            S(258), S(197), S(78), S(28), hwnd, (HMENU)ID_BTN_PROXY_ON, nullptr, nullptr);
        CreateWindowW(L"BUTTON", L"OFF", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
            S(344), S(197), S(78), S(28), hwnd, (HMENU)ID_BTN_PROXY_OFF, nullptr, nullptr);

        CreateWindowW(L"STATIC", L"* TG PROXY: STOPPED",
            WS_CHILD | WS_VISIBLE | SS_CENTER,
            S(26), S(250), S(396), S(18), hwnd, (HMENU)ID_LBL_TG, nullptr, nullptr);
        CreateWindowW(L"BUTTON", L"START TG PROXY", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
            S(26), S(274), S(192), S(30), hwnd, (HMENU)ID_BTN_TG_ON, nullptr, nullptr);
        CreateWindowW(L"BUTTON", L"STOP TG PROXY", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
            S(230), S(274), S(192), S(30), hwnd, (HMENU)ID_BTN_TG_OFF, nullptr, nullptr);

        CreateWindowW(L"STATIC", L"SITE LIST (my-list.txt)",
            WS_CHILD | WS_VISIBLE | SS_CENTER,
            S(26), S(328), S(396), S(18), hwnd, (HMENU)ID_LBL_SITES_HDR, nullptr, nullptr);
        CreateWindowW(L"EDIT", L"", WS_CHILD | WS_VISIBLE | WS_BORDER | ES_AUTOHSCROLL,
            S(26), S(350), S(174), S(25), hwnd, (HMENU)ID_EDIT_SITE, nullptr, nullptr);
        CreateWindowW(L"BUTTON", L"+ Add", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
            S(206), S(349), S(72), S(27), hwnd, (HMENU)ID_BTN_ADD_SITE, nullptr, nullptr);
        CreateWindowW(L"BUTTON", L"Delete", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
            S(284), S(349), S(72), S(27), hwnd, (HMENU)ID_BTN_DEL_SITE, nullptr, nullptr);
        CreateWindowW(L"BUTTON", L"File", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
            S(362), S(349), S(60), S(27), hwnd, (HMENU)ID_BTN_OPEN_LIST, nullptr, nullptr);
        gSiteList = CreateWindowW(L"LISTBOX", L"",
            WS_CHILD | WS_VISIBLE | WS_BORDER | WS_VSCROLL | LBS_NOTIFY,
            S(26), S(382), S(396), S(94), hwnd, (HMENU)ID_LIST_SITES, nullptr, nullptr);
        ApplyDarkScrollbar(gSiteList);

        CreateWindowW(L"STATIC", L"WINWS.EXE LOGS", WS_CHILD | WS_VISIBLE,
            S(26), S(498), S(396), S(18), hwnd, (HMENU)ID_LBL_LOGS_HDR, nullptr, nullptr);
        gLogEdit = CreateWindowW(L"EDIT", L"",
            WS_CHILD | WS_VISIBLE | WS_BORDER | WS_VSCROLL | ES_MULTILINE | ES_READONLY | ES_AUTOVSCROLL,
            S(26), S(520), S(396), S(92), hwnd, (HMENU)ID_EDIT_LOGS, nullptr, nullptr);
        ApplyDarkScrollbar(gLogEdit);

        CreateWindowW(L"BUTTON", L"Start with Windows",
            WS_CHILD | WS_VISIBLE | BS_AUTOCHECKBOX,
            S(18), S(628), S(280), S(22), hwnd, (HMENU)ID_CHK_AUTOSTART, nullptr, nullptr);
        CreateWindowW(L"STATIC", L"", WS_CHILD | WS_VISIBLE,
            S(18), S(654), S(412), S(20), hwnd, (HMENU)ID_LBL_ERROR, nullptr, nullptr);

        gTitleFont = CreateFontW(-S(20), 0, 0, 0, FW_BOLD, FALSE, FALSE, FALSE,
            DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
            CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_SWISS, L"Segoe UI");
        gUiFont = CreateFontW(-S(13), 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE,
            DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
            CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_SWISS, L"Segoe UI");
        gBoldFont = CreateFontW(-S(13), 0, 0, 0, FW_SEMIBOLD, FALSE, FALSE, FALSE,
            DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
            CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_SWISS, L"Segoe UI");
        gMonoFont = CreateFontW(-S(11), 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE,
            DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
            CLEARTYPE_QUALITY, FIXED_PITCH | FF_MODERN, L"Consolas");

        EnumChildWindows(hwnd, SetFontProc, reinterpret_cast<LPARAM>(gUiFont));
        SendDlgItemMessageW(hwnd, ID_LBL_TITLE, WM_SETFONT, reinterpret_cast<WPARAM>(gTitleFont), TRUE);
        SendDlgItemMessageW(hwnd, ID_LBL_ZAPRET, WM_SETFONT, reinterpret_cast<WPARAM>(gBoldFont), TRUE);
        SendDlgItemMessageW(hwnd, ID_LBL_PROXY, WM_SETFONT, reinterpret_cast<WPARAM>(gBoldFont), TRUE);
        SendDlgItemMessageW(hwnd, ID_LBL_TG, WM_SETFONT, reinterpret_cast<WPARAM>(gBoldFont), TRUE);
        SendMessageW(gLogEdit, WM_SETFONT, reinterpret_cast<WPARAM>(gMonoFont), TRUE);

        std::ifstream pIn(GetAppDirPath() / L"proxy.txt");
        std::string savedProxy;
        if (std::getline(pIn, savedProxy)) {
            savedProxy = Trim(savedProxy);
            std::wstring wpStr = Utf8ToWide(savedProxy.c_str(), static_cast<int>(savedProxy.size()));
            SetDlgItemTextW(hwnd, ID_EDIT_PROXY, wpStr.c_str());
        }

        CheckDlgButton(hwnd, ID_CHK_AUTOSTART, IsAutostartEnabled() ? BST_CHECKED : BST_UNCHECKED);
        LoadSites();
        RefreshSiteList();
        gProxyOn = IsProxyEnabled();
        gTgOn = IsProcessRunning(L"TgWsProxy.exe");
        UpdateStatusLabels();
        SetTimer(hwnd, ID_TIMER_STATUS, 2500, nullptr);
        StartZapret();
        return 0;
    }
    case WM_SYSCOMMAND:
        if ((wp & 0xFFF0) == SC_MINIMIZE) { ShowWindow(hwnd, SW_HIDE); return 0; }
        break;
    case WM_ERASEBKGND: {
        HDC hdc = reinterpret_cast<HDC>(wp);
        RECT rc{};
        GetClientRect(hwnd, &rc);
        FillRect(hdc, &rc, gBgBrush);
        DrawCard(hdc, 14, 52, 420, 106);
        DrawCard(hdc, 14, 164, 420, 72);
        DrawCard(hdc, 14, 242, 420, 72);
        DrawCard(hdc, 14, 320, 420, 166);
        DrawCard(hdc, 14, 492, 420, 128);
        return 1;
    }
    case WM_MEASUREITEM: {
        auto* mis = reinterpret_cast<MEASUREITEMSTRUCT*>(lp);
        if (mis && mis->CtlID == ID_CMB_STRATEGY) { mis->itemHeight = S(22); return TRUE; }
        return FALSE;
    }
    case WM_DRAWITEM: {
        auto* dis = reinterpret_cast<const DRAWITEMSTRUCT*>(lp);
        if (!dis) return FALSE;
        if (dis->CtlType == ODT_BUTTON) { DrawStyledButton(dis); return TRUE; }
        if (dis->CtlType == ODT_COMBOBOX && dis->CtlID == ID_CMB_STRATEGY) { DrawStyledComboItem(dis); return TRUE; }
        return FALSE;
    }
    case WM_CTLCOLORSTATIC: {
        HDC hdc = reinterpret_cast<HDC>(wp);
        HWND ctrl = reinterpret_cast<HWND>(lp);
        if (ctrl == gLogEdit) {
            SetBkMode(hdc, OPAQUE);
            SetBkColor(hdc, COL_INPUT);
            SetTextColor(hdc, COL_MUTED);
            return reinterpret_cast<LRESULT>(gInputBrush);
        }
        SetBkMode(hdc, TRANSPARENT);
        int id = GetDlgCtrlID(ctrl);
        if (id == ID_LBL_ZAPRET) { SetTextColor(hdc, gZapretRunning ? COL_GREEN : COL_RED); return reinterpret_cast<LRESULT>(gCardBrush); }
        if (id == ID_LBL_PROXY)  { SetTextColor(hdc, gProxyOn ? COL_BLUE : COL_RED); return reinterpret_cast<LRESULT>(gCardBrush); }
        if (id == ID_LBL_TG)     { SetTextColor(hdc, gTgOn ? COL_BLUE : COL_RED); return reinterpret_cast<LRESULT>(gCardBrush); }
        if (id == ID_LBL_ERROR)  { SetTextColor(hdc, COL_RED); return reinterpret_cast<LRESULT>(gBgBrush); }
        if (id == ID_LBL_TITLE || id == ID_CHK_AUTOSTART) { SetTextColor(hdc, COL_TEXT); return reinterpret_cast<LRESULT>(gBgBrush); }
        SetTextColor(hdc, COL_TEXT);
        return reinterpret_cast<LRESULT>(gCardBrush);
    }
    case WM_CTLCOLORBTN: {
        HDC hdc = reinterpret_cast<HDC>(wp);
        SetBkMode(hdc, TRANSPARENT);
        SetTextColor(hdc, COL_TEXT);
        return reinterpret_cast<LRESULT>(gBgBrush);
    }
    case WM_CTLCOLOREDIT:
    case WM_CTLCOLORLISTBOX: {
        HDC hdc = reinterpret_cast<HDC>(wp);
        HWND ctrl = reinterpret_cast<HWND>(lp);
        SetBkMode(hdc, OPAQUE);
        SetBkColor(hdc, COL_INPUT);
        SetTextColor(hdc, ctrl == gLogEdit ? COL_MUTED : COL_TEXT);
        return reinterpret_cast<LRESULT>(gInputBrush);
    }
    case WM_APPEND_LOG: {
        std::wstring batch;
        {
            std::lock_guard<std::mutex> lock(gLogMutex);
            gLogPosted = false;
            while (!gLogQueue.empty()) { batch += gLogQueue.front(); gLogQueue.pop_front(); }
        }
        if (!batch.empty() && gLogEdit) {
            int len = GetWindowTextLengthW(gLogEdit);
            if (len > 20000) {
                SendMessageW(gLogEdit, EM_SETSEL, 0, 10000);
                SendMessageW(gLogEdit, EM_REPLACESEL, FALSE, reinterpret_cast<LPARAM>(L""));
                len = GetWindowTextLengthW(gLogEdit);
            }
            SendMessageW(gLogEdit, EM_SETSEL, len, len);
            SendMessageW(gLogEdit, EM_REPLACESEL, FALSE, reinterpret_cast<LPARAM>(batch.c_str()));
            InvalidateRect(gLogEdit, nullptr, TRUE);
        }
        return 0;
    }
    case WM_TIMER: {
        if (wp == ID_TIMER_STATUS) {
            bool prevZ = gZapretRunning.load(), prevP = gProxyOn, prevT = gTgOn;
            bool alive = gZapretProc.hProcess && (WaitForSingleObject(gZapretProc.hProcess, 0) == WAIT_TIMEOUT);
            if (!alive && gZapretProc.hProcess) {
                CloseHandle(gZapretProc.hProcess);
                gZapretProc.hProcess = nullptr;
                if (gZapretProc.hThread) { CloseHandle(gZapretProc.hThread); gZapretProc.hThread = nullptr; }
            }
            gZapretRunning = alive;
            gProxyOn = IsProxyEnabled();
            gTgOn = IsProcessRunning(L"TgWsProxy.exe");
            if (prevZ != gZapretRunning.load() || prevP != gProxyOn || prevT != gTgOn) UpdateStatusLabels();
        }
        return 0;
    }
    case WM_COMMAND: {
        int id = LOWORD(wp), code = HIWORD(wp);
        if (id == ID_CMB_STRATEGY && code == CBN_SELCHANGE) {
            int idx = static_cast<int>(SendDlgItemMessageW(hwnd, ID_CMB_STRATEGY, CB_GETCURSEL, 0, 0));
            if (idx >= 0 && idx < static_cast<int>(std::size(STRATEGIES))) {
                SaveMode(idx);
                if (gZapretRunning.load()) StartZapret();
            }
        } else if (id == ID_BTN_ZAPRET_ON) StartZapret();
        else if (id == ID_BTN_ZAPRET_OFF) StopZapret();
        else if (id == ID_BTN_PROXY_ON) EnableProxy();
        else if (id == ID_BTN_PROXY_OFF) DisableProxy();
        else if (id == ID_BTN_TG_ON) StartTgProxy();
        else if (id == ID_BTN_TG_OFF) StopTgProxy();
        else if (id == ID_BTN_OPEN_LIST) {
            std::wstring listPath = (GetAppDirPath() / L"my-list.txt").wstring();
            ShellExecuteW(hwnd, L"open", listPath.c_str(), nullptr, nullptr, SW_SHOWNORMAL);
        } else if (id == ID_CHK_AUTOSTART) {
            SetAutostart(IsDlgButtonChecked(hwnd, ID_CHK_AUTOSTART) == BST_CHECKED);
        } else if (id == ID_BTN_ADD_SITE) {
            wchar_t buf[256]{};
            GetDlgItemTextW(hwnd, ID_EDIT_SITE, buf, 256);
            std::string d = NormalizeDomain(WideToUtf8(buf));
            if (d.empty()) {
                SetError(L"Enter a valid domain, e.g. example.com");
            } else {
                SetError(L"");
                if (std::find(gSites.begin(), gSites.end(), d) == gSites.end()) {
                    gSites.push_back(d);
                    SaveSites();
                    RefreshSiteList();
                    if (gZapretRunning.load()) StartZapret();
                }
                SetDlgItemTextW(hwnd, ID_EDIT_SITE, L"");
            }
        } else if (id == ID_BTN_DEL_SITE) {
            int sel = static_cast<int>(SendMessageW(gSiteList, LB_GETCURSEL, 0, 0));
            if (sel >= 0 && static_cast<size_t>(sel) < gSites.size()) {
                gSites.erase(gSites.begin() + sel);
                SaveSites();
                RefreshSiteList();
                if (gZapretRunning.load()) StartZapret();
            }
        }
        return 0;
    }
    case WM_TRAYICON: {
        if (lp == WM_LBUTTONUP || lp == WM_LBUTTONDBLCLK) RestoreFromTray(hwnd);
        else if (lp == WM_RBUTTONUP || lp == WM_CONTEXTMENU) {
            HMENU m = CreatePopupMenu();
            AppendMenuW(m, MF_STRING, ID_TRAY_OPEN, L"Open");
            AppendMenuW(m, MF_STRING, ID_TRAY_EXIT, L"Exit");
            POINT pt{};
            GetCursorPos(&pt);
            SetForegroundWindow(hwnd);
            int cmd = TrackPopupMenu(m, TPM_RETURNCMD | TPM_RIGHTBUTTON, pt.x, pt.y, 0, hwnd, nullptr);
            PostMessageW(hwnd, WM_NULL, 0, 0);
            DestroyMenu(m);
            if (cmd == ID_TRAY_OPEN) RestoreFromTray(hwnd);
            else if (cmd == ID_TRAY_EXIT) DestroyWindow(hwnd);
        }
        return 0;
    }
    case WM_CLOSE:
        DestroyWindow(hwnd);
        return 0;
    case WM_DESTROY:
        KillTimer(hwnd, ID_TIMER_STATUS);
        StopZapret();
        StopTgProxy();
        if (IsProxyEnabled()) SetWindowsProxy(false, L"");
        ClearLogQueue();
        Shell_NotifyIconW(NIM_DELETE, &gTray);
        if (gBgBrush) DeleteObject(gBgBrush);
        if (gCardBrush) DeleteObject(gCardBrush);
        if (gInputBrush) DeleteObject(gInputBrush);
        if (gSelBrush) DeleteObject(gSelBrush);
        if (gTitleFont) DeleteObject(gTitleFont);
        if (gUiFont) DeleteObject(gUiFont);
        if (gBoldFont) DeleteObject(gBoldFont);
        if (gMonoFont) DeleteObject(gMonoFont);
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(hwnd, msg, wp, lp);
}

int WINAPI wWinMain(HINSTANCE hInst, HINSTANCE, PWSTR, int nShow) {
    EnablePerMonitorDpi();
    EnsureAdmin();
    HANDLE mutex = CreateMutexW(nullptr, TRUE, L"MyZapretLauncher_Unique_ID");
    if (mutex && GetLastError() == ERROR_ALREADY_EXISTS) {
        HWND existing = FindWindowW(L"MyZapretLauncherCppClass", nullptr);
        if (existing) RestoreFromTray(existing);
        CloseHandle(mutex);
        return 0;
    }
    WNDCLASSW wc{};
    wc.lpfnWndProc = WndProc;
    wc.hInstance = hInst;
    wc.hCursor = LoadCursor(nullptr, IDC_ARROW);
    wc.lpszClassName = L"MyZapretLauncherCppClass";
    RegisterClassW(&wc);

    gWnd = CreateWindowW(wc.lpszClassName, L"My Zapret & Proxy (C++)",
        WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX,
        CW_USEDEFAULT, CW_USEDEFAULT, 464, 718,
        nullptr, nullptr, hInst, nullptr);

    gTray.cbSize = sizeof(gTray);
    gTray.hWnd = gWnd;
    gTray.uID = 1;
    gTray.uFlags = NIF_ICON | NIF_MESSAGE | NIF_TIP;
    gTray.uCallbackMessage = WM_TRAYICON;
    gTray.hIcon = LoadIcon(nullptr, IDI_APPLICATION);
    wcscpy_s(gTray.szTip, L"Zapret Launcher");
    Shell_NotifyIconW(NIM_ADD, &gTray);

    ShowWindow(gWnd, nShow);
    UpdateWindow(gWnd);
    MSG msg{};
    while (GetMessageW(&msg, nullptr, 0, 0)) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    if (mutex) CloseHandle(mutex);
    return 0;
}
