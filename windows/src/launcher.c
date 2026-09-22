#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winsock2.h>
#include <ws2tcpip.h>
#include <shellapi.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <commctrl.h>
#include <shlobj.h>

#pragma comment(lib, "ws2_32.lib")

/* Global splash window state */
static HWND g_hSplashWnd = NULL;
static const char* g_splash_status = "Lokal server ishga tushirilmoqda...";
static int g_splash_progress = 15;

/* Splash window procedure */
static LRESULT CALLBACK SplashWndProc(HWND hwnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    switch (msg) {
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC hdc = BeginPaint(hwnd, &ps);
        RECT rc;
        GetClientRect(hwnd, &rc);

        /* Deep Navy/Slate ERP Background: #0f172a (RGB: 15, 23, 42) */
        HBRUSH bgBrush = CreateSolidBrush(RGB(15, 23, 42));
        FillRect(hdc, &rc, bgBrush);
        DeleteObject(bgBrush);

        /* Sleek Cyan Border: #38bdf8 */
        HPEN borderPen = CreatePen(PS_SOLID, 2, RGB(56, 189, 248));
        HGDIOBJ oldPen = SelectObject(hdc, borderPen);
        HGDIOBJ oldBrush = SelectObject(hdc, GetStockObject(NULL_BRUSH));
        Rectangle(hdc, 0, 0, rc.right, rc.bottom);
        SelectObject(hdc, oldPen);
        SelectObject(hdc, oldBrush);
        DeleteObject(borderPen);

        SetBkMode(hdc, TRANSPARENT);

        /* App Title: PROMEAT ERP */
        HFONT hFontTitle = CreateFontA(24, 0, 0, 0, FW_BOLD, FALSE, FALSE, FALSE,
            DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH, "Segoe UI");
        HGDIOBJ oldFont = SelectObject(hdc, hFontTitle);
        SetTextColor(hdc, RGB(56, 189, 248)); /* Sky blue #38bdf8 */
        RECT rcTitle = { 20, 24, rc.right - 20, 60 };
        DrawTextA(hdc, "PROMEAT ERP", -1, &rcTitle, DT_CENTER | DT_SINGLELINE);

        /* Subtitle */
        HFONT hFontSub = CreateFontA(14, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE,
            DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH, "Segoe UI");
        SelectObject(hdc, hFontSub);
        SetTextColor(hdc, RGB(148, 163, 184)); /* Slate #94a3b8 */
        RECT rcSub = { 20, 62, rc.right - 20, 88 };
        DrawTextA(hdc, "Go'sht va Kolbasa Zavodi Boshqaruv Tizimi", -1, &rcSub, DT_CENTER | DT_SINGLELINE);

        /* Status text */
        HFONT hFontStatus = CreateFontA(13, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE,
            DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH, "Segoe UI");
        SelectObject(hdc, hFontStatus);
        SetTextColor(hdc, RGB(226, 232, 240)); /* Light #e2e8f0 */
        RECT rcStatus = { 30, 110, rc.right - 30, 134 };
        DrawTextA(hdc, g_splash_status, -1, &rcStatus, DT_CENTER | DT_SINGLELINE);

        /* Progress Bar background: #1e293b */
        RECT rcBar = { 45, 142, rc.right - 45, 156 };
        HBRUSH barBg = CreateSolidBrush(RGB(30, 41, 59));
        FillRect(hdc, &rcBar, barBg);
        DeleteObject(barBg);

        /* Progress Bar fill: #0ea5e9 */
        int barWidth = rcBar.right - rcBar.left;
        int fillWidth = (barWidth * g_splash_progress) / 100;
        if (fillWidth > barWidth) fillWidth = barWidth;
        if (fillWidth < 4) fillWidth = 4;

        RECT rcFill = { rcBar.left, rcBar.top, rcBar.left + fillWidth, rcBar.bottom };
        HBRUSH barFill = CreateSolidBrush(RGB(14, 165, 233));
        FillRect(hdc, &rcFill, barFill);
        DeleteObject(barFill);

        /* Footer */
        HFONT hFontFooter = CreateFontA(11, 0, 0, 0, FW_LIGHT, FALSE, FALSE, FALSE,
            DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH, "Segoe UI");
        SelectObject(hdc, hFontFooter);
        SetTextColor(hdc, RGB(100, 116, 139)); /* Slate #64748b */
        RECT rcFooter = { 20, 178, rc.right - 20, 200 };
        DrawTextA(hdc, "Mustaqil Ishchi Oyna (Standalone Shell v2.0)", -1, &rcFooter, DT_CENTER | DT_SINGLELINE);

        SelectObject(hdc, oldFont);
        DeleteObject(hFontTitle);
        DeleteObject(hFontSub);
        DeleteObject(hFontStatus);
        DeleteObject(hFontFooter);

        EndPaint(hwnd, &ps);
        return 0;
    }
    case WM_ERASEBKGND:
        return 1;
    case WM_DESTROY:
        g_hSplashWnd = NULL;
        return 0;
    }
    return DefWindowProcA(hwnd, msg, wParam, lParam);
}

static void CreateSplash(HINSTANCE hInstance) {
    WNDCLASSA wc;
    ZeroMemory(&wc, sizeof(wc));
    wc.lpfnWndProc = SplashWndProc;
    wc.hInstance = hInstance;
    wc.lpszClassName = "PromeatSplashClass";
    wc.hCursor = LoadCursorA(NULL, IDC_ARROW);
    wc.hIcon = LoadIconA(hInstance, MAKEINTRESOURCEA(1));
    RegisterClassA(&wc);

    int w = 460, h = 216;
    int x = (GetSystemMetrics(SM_CXSCREEN) - w) / 2;
    int y = (GetSystemMetrics(SM_CYSCREEN) - h) / 2;

    g_hSplashWnd = CreateWindowExA(
        WS_EX_TOPMOST | WS_EX_TOOLWINDOW,
        "PromeatSplashClass",
        "PROMEAT ERP Yuklanmoqda...",
        WS_POPUP | WS_VISIBLE,
        x, y, w, h,
        NULL, NULL, hInstance, NULL);

    UpdateWindow(g_hSplashWnd);
}

static void UpdateSplash(const char* status, int progress) {
    if (g_hSplashWnd) {
        g_splash_status = status;
        g_splash_progress = progress;
        InvalidateRect(g_hSplashWnd, NULL, FALSE);
        UpdateWindow(g_hSplashWnd);

        MSG msg;
        while (PeekMessageA(&msg, NULL, 0, 0, PM_REMOVE)) {
            TranslateMessage(&msg);
            DispatchMessageA(&msg);
        }
    }
}

static void CloseSplash(void) {
    if (g_hSplashWnd) {
        DestroyWindow(g_hSplashWnd);
        g_hSplashWnd = NULL;
    }
}

/* Port listener check */
static int is_port_listening(int port) {
    WSADATA wsa;
    if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) return 0;

    SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s == INVALID_SOCKET) {
        WSACleanup();
        return 0;
    }

    struct sockaddr_in addr;
    addr.sin_family = AF_INET;
    addr.sin_port = htons((unsigned short)port);
    addr.sin_addr.s_addr = inet_addr("127.0.0.1");

    unsigned long mode = 1;
    ioctlsocket(s, FIONBIO, &mode);

    connect(s, (struct sockaddr*)&addr, sizeof(addr));

    fd_set write_fds;
    FD_ZERO(&write_fds);
    FD_SET(s, &write_fds);

    struct timeval tv;
    tv.tv_sec = 0;
    tv.tv_usec = 250000; /* 250ms */

    int ret = select(0, NULL, &write_fds, NULL, &tv);
    int connected = (ret > 0);

    closesocket(s);
    WSACleanup();
    return connected;
}

static void get_app_dir(char* buffer, size_t size) {
    GetModuleFileNameA(NULL, buffer, (DWORD)size);
    char* last_slash = strrchr(buffer, '\\');
    if (last_slash) *last_slash = '\0';
}

static BOOL check_file_exists(const char* path) {
    if (!path || !path[0]) return FALSE;
    DWORD attr = GetFileAttributesA(path);
    return (attr != INVALID_FILE_ATTRIBUTES && !(attr & FILE_ATTRIBUTE_DIRECTORY));
}

static BOOL get_reg_app_path(HKEY root, const char* subkey, char* out_path, size_t max_size) {
    HKEY hKey;
    if (RegOpenKeyExA(root, subkey, 0, KEY_READ, &hKey) == ERROR_SUCCESS) {
        DWORD size = (DWORD)max_size;
        DWORD type = 0;
        LONG res = RegQueryValueExA(hKey, NULL, NULL, &type, (LPBYTE)out_path, &size);
        RegCloseKey(hKey);
        if (res == ERROR_SUCCESS && (type == REG_SZ || type == REG_EXPAND_SZ)) {
            if (out_path[0] == '"') {
                size_t len = strlen(out_path);
                if (len > 2 && out_path[len - 1] == '"') {
                    memmove(out_path, out_path + 1, len - 2);
                    out_path[len - 2] = '\0';
                }
            }
            if (check_file_exists(out_path)) return TRUE;
        }
    }
    return FALSE;
}

/* Detect available Chromium engine (Edge, Chrome, Brave) for standalone window shell */
static BOOL find_chromium_engine(char* out_path, size_t max_size) {
    /* 1. Check Registry App Paths for Edge */
    if (get_reg_app_path(HKEY_LOCAL_MACHINE, "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\msedge.exe", out_path, max_size)) return TRUE;
    if (get_reg_app_path(HKEY_CURRENT_USER, "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\msedge.exe", out_path, max_size)) return TRUE;

    /* 2. Check Registry App Paths for Chrome */
    if (get_reg_app_path(HKEY_LOCAL_MACHINE, "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\chrome.exe", out_path, max_size)) return TRUE;
    if (get_reg_app_path(HKEY_CURRENT_USER, "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\chrome.exe", out_path, max_size)) return TRUE;

    /* 3. Check Registry App Paths for Brave */
    if (get_reg_app_path(HKEY_LOCAL_MACHINE, "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\brave.exe", out_path, max_size)) return TRUE;

    /* 4. Common standard file system paths */
    char prog_files_x86[MAX_PATH];
    char prog_files[MAX_PATH];
    char local_app_data[MAX_PATH];

    GetEnvironmentVariableA("ProgramFiles(x86)", prog_files_x86, MAX_PATH);
    GetEnvironmentVariableA("ProgramFiles", prog_files, MAX_PATH);
    GetEnvironmentVariableA("LOCALAPPDATA", local_app_data, MAX_PATH);

    const char* candidates[16];
    char buf[16][MAX_PATH];
    int count = 0;

    /* Microsoft Edge */
    if (prog_files_x86[0]) {
        snprintf(buf[count], MAX_PATH, "%s\\Microsoft\\Edge\\Application\\msedge.exe", prog_files_x86);
        candidates[count] = buf[count]; count++;
    }
    if (prog_files[0]) {
        snprintf(buf[count], MAX_PATH, "%s\\Microsoft\\Edge\\Application\\msedge.exe", prog_files);
        candidates[count] = buf[count]; count++;
    }
    if (local_app_data[0]) {
        snprintf(buf[count], MAX_PATH, "%s\\Microsoft\\Edge\\Application\\msedge.exe", local_app_data);
        candidates[count] = buf[count]; count++;
    }

    /* Google Chrome */
    if (prog_files[0]) {
        snprintf(buf[count], MAX_PATH, "%s\\Google\\Chrome\\Application\\chrome.exe", prog_files);
        candidates[count] = buf[count]; count++;
    }
    if (prog_files_x86[0]) {
        snprintf(buf[count], MAX_PATH, "%s\\Google\\Chrome\\Application\\chrome.exe", prog_files_x86);
        candidates[count] = buf[count]; count++;
    }
    if (local_app_data[0]) {
        snprintf(buf[count], MAX_PATH, "%s\\Google\\Chrome\\Application\\chrome.exe", local_app_data);
        candidates[count] = buf[count]; count++;
    }

    /* Brave Browser */
    if (prog_files[0]) {
        snprintf(buf[count], MAX_PATH, "%s\\BraveSoftware\\Brave-Browser\\Application\\brave.exe", prog_files);
        candidates[count] = buf[count]; count++;
    }
    if (local_app_data[0]) {
        snprintf(buf[count], MAX_PATH, "%s\\BraveSoftware\\Brave-Browser\\Application\\brave.exe", local_app_data);
        candidates[count] = buf[count]; count++;
    }

    /* Hardcoded drive fallbacks */
    candidates[count] = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe"; count++;
    candidates[count] = "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe"; count++;
    candidates[count] = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"; count++;
    candidates[count] = "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe"; count++;

    for (int i = 0; i < count; i++) {
        if (check_file_exists(candidates[i])) {
            strncpy(out_path, candidates[i], max_size - 1);
            out_path[max_size - 1] = '\0';
            return TRUE;
        }
    }

    return FALSE;
}

/* Stop local python server cleanly */
static void stop_local_server(int port, HANDLE hProcess) {
    if (hProcess && hProcess != INVALID_HANDLE_VALUE) {
        TerminateProcess(hProcess, 0);
        WaitForSingleObject(hProcess, 1000);
        CloseHandle(hProcess);
    }

    if (is_port_listening(port)) {
        char kill_cmd[512];
        snprintf(kill_cmd, sizeof(kill_cmd),
            "cmd.exe /c \"for /f \\\"tokens=5\\\" %%a in ('netstat -aon ^| findstr /r \\\":%d[ ]\\\" ^| findstr /i \\\"LISTENING\\\"') do taskkill /F /PID %%a >nul 2>&1\"",
            port);

        STARTUPINFOA si;
        PROCESS_INFORMATION pi;
        ZeroMemory(&si, sizeof(si));
        si.cb = sizeof(si);
        si.dwFlags = STARTF_USESHOWWINDOW;
        si.wShowWindow = SW_HIDE;
        ZeroMemory(&pi, sizeof(pi));

        if (CreateProcessA(NULL, kill_cmd, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, NULL, &si, &pi)) {
            WaitForSingleObject(pi.hProcess, 2000);
            CloseHandle(pi.hProcess);
            CloseHandle(pi.hThread);
        }
    }
}

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow) {
    /* 1. Prevent duplicate instances */
    HANDLE hMutex = CreateMutexA(NULL, TRUE, "PromeatERP_SingleInstance_Mutex_v2");
    if (GetLastError() == ERROR_ALREADY_EXISTS) {
        /* Application is already running - focus existing window */
        HWND hwndExisting = FindWindowA(NULL, "PROMEAT ERP - Kolbasa Zavodi & 1C Integratsiya");
        if (!hwndExisting) hwndExisting = FindWindowA("Chrome_WidgetWin_1", NULL);
        if (hwndExisting) {
            ShowWindow(hwndExisting, SW_RESTORE);
            SetForegroundWindow(hwndExisting);
        }
        if (hMutex) CloseHandle(hMutex);
        return 0;
    }

    char app_dir[MAX_PATH];
    get_app_dir(app_dir, sizeof(app_dir));

    char ini_path[MAX_PATH];
    snprintf(ini_path, sizeof(ini_path), "%s\\config.ini", app_dir);

    char server_url[512];
    GetPrivateProfileStringA("Server", "URL", "http://localhost:8080", server_url, sizeof(server_url), ini_path);

    int auto_start = GetPrivateProfileIntA("Server", "AutoStartLocalServer", 1, ini_path);
    int port = GetPrivateProfileIntA("Server", "Port", 8080, ini_path);

    int is_local = (strstr(server_url, "localhost") != NULL || strstr(server_url, "127.0.0.1") != NULL);

    /* Show smooth native splash screen */
    CreateSplash(hInstance);
    UpdateSplash("Tizim ishga tushirilmoqda...", 20);

    PROCESS_INFORMATION piServer;
    ZeroMemory(&piServer, sizeof(piServer));
    BOOL bServerStartedByUs = FALSE;

    /* 2. Start local backend if needed */
    if (is_local && auto_start) {
        if (!is_port_listening(port)) {
            UpdateSplash("Lokal ERP server va ma'lumotlar bazasi yuklanmoqda...", 35);

            char pythonw[MAX_PATH];
            snprintf(pythonw, sizeof(pythonw), "%s\\runtime\\pythonw.exe", app_dir);
            if (!check_file_exists(pythonw)) {
                snprintf(pythonw, sizeof(pythonw), "%s\\runtime\\python.exe", app_dir);
            }

            char server_script[MAX_PATH];
            snprintf(server_script, sizeof(server_script), "%s\\app\\backend\\server.py", app_dir);

            if (check_file_exists(pythonw) && check_file_exists(server_script)) {
                char cmd[MAX_PATH * 3];
                snprintf(cmd, sizeof(cmd), "\"%s\" \"%s\" --port %d", pythonw, server_script, port);

                STARTUPINFOA si;
                ZeroMemory(&si, sizeof(si));
                si.cb = sizeof(si);
                si.dwFlags = STARTF_USESHOWWINDOW;
                si.wShowWindow = SW_HIDE;

                char work_dir[MAX_PATH];
                snprintf(work_dir, sizeof(work_dir), "%s\\app", app_dir);

                if (CreateProcessA(NULL, cmd, NULL, NULL, FALSE, CREATE_NO_WINDOW | DETACHED_PROCESS, NULL, work_dir, &si, &piServer)) {
                    bServerStartedByUs = TRUE;
                    CloseHandle(piServer.hThread);

                    /* Wait for port to become active with animated splash progress */
                    for (int k = 0; k < 25; k++) {
                        Sleep(200);
                        int prog = 40 + (k * 2);
                        if (prog > 88) prog = 88;
                        UpdateSplash("Server ulanishi tekshirilmoqda...", prog);
                        if (is_port_listening(port)) break;
                    }
                }
            }
        }
    }

    UpdateSplash("Mustaqil ishchi oyna (Desktop Shell) tayyorlanmoqda...", 92);

    /* 3. Launch Standalone Native Application Shell (Obolochka) */
    char browser_exe[MAX_PATH] = {0};
    BOOL found_engine = find_chromium_engine(browser_exe, sizeof(browser_exe));

    if (found_engine) {
        /* Ensure isolated user-data-dir exists so it NEVER merges with running browser tabs */
        char profile_dir[MAX_PATH];
        snprintf(profile_dir, sizeof(profile_dir), "%s\\data\\webview_profile", app_dir);
        CreateDirectoryA(profile_dir, NULL);

        char cmd[2048];
        snprintf(cmd, sizeof(cmd),
            "\"%s\" --app=\"%s\" "
            "--user-data-dir=\"%s\" "
            "--app-id=\"PromeatERP\" "
            "--class=\"PromeatERP\" "
            "--window-size=1366,820 "
            "--no-first-run "
            "--no-default-browser-check "
            "--disable-background-mode "
            "--disable-features=Translate,OptimizationHints,MediaRouter,msEdgeStartupBoost "
            "--disable-component-update "
            "--disable-extensions",
            browser_exe, server_url, profile_dir);

        STARTUPINFOA si;
        PROCESS_INFORMATION piApp;
        ZeroMemory(&si, sizeof(si));
        si.cb = sizeof(si);
        ZeroMemory(&piApp, sizeof(piApp));

        if (CreateProcessA(NULL, cmd, NULL, NULL, FALSE, 0, NULL, app_dir, &si, &piApp)) {
            /* Keep splash visible until app window initializes */
            Sleep(500);
            CloseSplash();

            /* Supervise application window process */
            WaitForSingleObject(piApp.hProcess, INFINITE);

            CloseHandle(piApp.hProcess);
            CloseHandle(piApp.hThread);

            /* When the user closes the app window, cleanly shut down the server */
            if (bServerStartedByUs) {
                stop_local_server(port, piServer.hProcess);
            }

            if (hMutex) {
                ReleaseMutex(hMutex);
                CloseHandle(hMutex);
            }
            return 0;
        }
    }

    /* Fallback if no Chromium engine detected or CreateProcess failed */
    CloseSplash();
    ShellExecuteA(NULL, "open", server_url, NULL, NULL, SW_SHOWNORMAL);

    if (hMutex) {
        ReleaseMutex(hMutex);
        CloseHandle(hMutex);
    }
    return 0;
}

