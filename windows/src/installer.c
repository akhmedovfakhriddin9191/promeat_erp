#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commctrl.h>
#include <shlobj.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#pragma comment(lib, "comctl32.lib")
#pragma comment(lib, "shell32.lib")
#pragma comment(lib, "ole32.lib")

#define IDD_INSTALLER 101
#define IDC_DEST_PATH 1001
#define IDC_BROWSE_BTN 1002
#define IDC_SERVER_URL 1003
#define IDC_CHK_DESKTOP 1004
#define IDC_CHK_STARTMENU 1005
#define IDC_CHK_LAUNCH 1006
#define IDC_BTN_INSTALL 1007
#define IDC_BTN_CANCEL 1008
#define IDC_STATUS_TXT 1009
#define IDC_PROGRESS_BAR 1010

HWND g_hwnd;
HWND g_hEditDest, g_hEditUrl, g_hChkDesktop, g_hChkMenu, g_hChkLaunch;
HWND g_hBtnInstall, g_hBtnCancel, g_hStatusTxt, g_hProgress;
HFONT g_hFontTitle, g_hFontNormal;

static HRESULT CreateLink(LPCSTR lpszPathObj, LPCSTR lpszPathLink, LPCSTR lpszDesc, LPCSTR lpszIconPath, LPCSTR lpszWorkingDir) {
    HRESULT hres;
    IShellLinkA* psl;

    hres = CoCreateInstance(&CLSID_ShellLink, NULL, CLSCTX_INPROC_SERVER, &IID_IShellLinkA, (LPVOID*)&psl);
    if (SUCCEEDED(hres)) {
        IPersistFile* ppf;
        psl->lpVtbl->SetPath(psl, lpszPathObj);
        if (lpszDesc) psl->lpVtbl->SetDescription(psl, lpszDesc);
        if (lpszIconPath) psl->lpVtbl->SetIconLocation(psl, lpszIconPath, 0);
        if (lpszWorkingDir) psl->lpVtbl->SetWorkingDirectory(psl, lpszWorkingDir);

        hres = psl->lpVtbl->QueryInterface(psl, &IID_IPersistFile, (void**)&ppf);
        if (SUCCEEDED(hres)) {
            WCHAR wsz[MAX_PATH];
            MultiByteToWideChar(CP_ACP, 0, lpszPathLink, -1, wsz, MAX_PATH);
            hres = ppf->lpVtbl->Save(ppf, wsz, TRUE);
            ppf->lpVtbl->Release(ppf);
        }
        psl->lpVtbl->Release(psl);
    }
    return hres;
}

static BOOL ExtractResourceToFile(int res_id, const char* out_filepath) {
    HRSRC hRes = FindResourceA(NULL, MAKEINTRESOURCEA(res_id), "RCDATA");
    if (!hRes) return FALSE;

    HGLOBAL hMem = LoadResource(NULL, hRes);
    if (!hMem) return FALSE;

    DWORD size = SizeofResource(NULL, hRes);
    void* pData = LockResource(hMem);
    if (!pData || size == 0) return FALSE;

    FILE* f = fopen(out_filepath, "wb");
    if (!f) return FALSE;

    fwrite(pData, 1, size, f);
    fclose(f);
    return TRUE;
}

static DWORD WINAPI InstallThread(LPVOID lpParam) {
    char dest_dir[MAX_PATH];
    char server_url[512];
    GetWindowTextA(g_hEditDest, dest_dir, MAX_PATH);
    GetWindowTextA(g_hEditUrl, server_url, sizeof(server_url));

    BOOL bDesktop = (SendMessage(g_hChkDesktop, BM_GETCHECK, 0, 0) == BST_CHECKED);
    BOOL bStartMenu = (SendMessage(g_hChkMenu, BM_GETCHECK, 0, 0) == BST_CHECKED);
    BOOL bLaunch = (SendMessage(g_hChkLaunch, BM_GETCHECK, 0, 0) == BST_CHECKED);

    EnableWindow(g_hBtnInstall, FALSE);
    EnableWindow(g_hBtnCancel, FALSE);
    SetWindowTextA(g_hStatusTxt, "Fayllar tayyorlanmoqda...");
    SendMessage(g_hProgress, PBM_SETPOS, 15, 0);

    // 1. Temp ZIP ga resursni yozish
    char temp_zip[MAX_PATH];
    char temp_dir[MAX_PATH];
    GetTempPathA(MAX_PATH, temp_dir);
    snprintf(temp_zip, MAX_PATH, "%spromeat_setup_%lu.zip", temp_dir, GetCurrentProcessId());

    if (!ExtractResourceToFile(2001, temp_zip)) {
        MessageBoxA(g_hwnd, "Xatolik: O'rnatish resursini yuklab bo'lmadi!", "Xatolik", MB_ICONERROR);
        EnableWindow(g_hBtnInstall, TRUE);
        EnableWindow(g_hBtnCancel, TRUE);
        return 1;
    }

    SendMessage(g_hProgress, PBM_SETPOS, 35, 0);
    SetWindowTextA(g_hStatusTxt, "Fayllar o'rnatilmoqda (bu bir necha soniya olishi mumkin)...");

    // 2. Dest papkani yaratish
    CreateDirectoryA(dest_dir, NULL);

    // 3. Arxivni ochish (PowerShell / Tar orqali)
    char extract_cmd[2048];
    snprintf(extract_cmd, sizeof(extract_cmd),
        "powershell.exe -NoProfile -ExecutionPolicy Bypass -Command \"Expand-Archive -Force -LiteralPath '%s' -DestinationPath '%s'\"",
        temp_zip, dest_dir);

    STARTUPINFOA si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESHOWWINDOW;
    si.wShowWindow = SW_HIDE;
    ZeroMemory(&pi, sizeof(pi));

    if (CreateProcessA(NULL, extract_cmd, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, NULL, &si, &pi)) {
        WaitForSingleObject(pi.hProcess, 60000);
        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
    }

    DeleteFileA(temp_zip);
    SendMessage(g_hProgress, PBM_SETPOS, 70, 0);
    SetWindowTextA(g_hStatusTxt, "Sozlamalar va yorliqlar yaratilmoqda...");

    // 4. config.ini ni yangilash
    char ini_file[MAX_PATH];
    snprintf(ini_file, MAX_PATH, "%s\\config.ini", dest_dir);
    WritePrivateProfileStringA("Server", "URL", server_url, ini_file);
    WritePrivateProfileStringA("Server", "AutoStartLocalServer", "1", ini_file);
    WritePrivateProfileStringA("Server", "AppMode", "1", ini_file);
    WritePrivateProfileStringA("Server", "Port", "8080", ini_file);

    // 5. Yorliqlar yaratish
    CoInitialize(NULL);
    char app_exe[MAX_PATH], icon_path[MAX_PATH], stop_exe[MAX_PATH], unins_exe[MAX_PATH];
    snprintf(app_exe, MAX_PATH, "%s\\PromeatERP.exe", dest_dir);
    snprintf(icon_path, MAX_PATH, "%s\\resources\\promeat.ico", dest_dir);
    snprintf(stop_exe, MAX_PATH, "%s\\PromeatERP_Stop.exe", dest_dir);
    snprintf(unins_exe, MAX_PATH, "%s\\Uninstall.exe", dest_dir);

    if (bDesktop) {
        char desktop[MAX_PATH];
        if (SHGetFolderPathA(NULL, CSIDL_DESKTOPDIRECTORY, NULL, 0, desktop) == S_OK) {
            char lnk[MAX_PATH];
            snprintf(lnk, MAX_PATH, "%s\\PROMEAT ERP.lnk", desktop);
            CreateLink(app_exe, lnk, "PROMEAT ERP - Zavod Boshqaruv Tizimi", icon_path, dest_dir);
        }
    }

    if (bStartMenu) {
        char programs[MAX_PATH];
        if (SHGetFolderPathA(NULL, CSIDL_PROGRAMS, NULL, 0, programs) == S_OK) {
            char menu_dir[MAX_PATH];
            snprintf(menu_dir, MAX_PATH, "%s\\PROMEAT ERP", programs);
            CreateDirectoryA(menu_dir, NULL);

            char lnk1[MAX_PATH], lnk2[MAX_PATH], lnk3[MAX_PATH];
            snprintf(lnk1, MAX_PATH, "%s\\PROMEAT ERP.lnk", menu_dir);
            snprintf(lnk2, MAX_PATH, "%s\\PROMEAT ERP To'xtatish.lnk", menu_dir);
            snprintf(lnk3, MAX_PATH, "%s\\Dasturni o'chirish.lnk", menu_dir);

            CreateLink(app_exe, lnk1, "PROMEAT ERP", icon_path, dest_dir);
            CreateLink(stop_exe, lnk2, "PROMEAT ERP To'xtatish", icon_path, dest_dir);
            CreateLink(unins_exe, lnk3, "PROMEAT ERP O'chirish", icon_path, dest_dir);
        }
    }
    CoUninitialize();

    // 6. Windows Registry da Uninstall ro'yxatiga kiritish
    HKEY hKey;
    if (RegCreateKeyExA(HKEY_CURRENT_USER, "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\PromeatERP", 
        0, NULL, 0, KEY_WRITE, NULL, &hKey, NULL) == ERROR_SUCCESS) {
        
        const char* name = "PROMEAT ERP 2.0";
        const char* ver = "2.0.0.0";
        const char* pub = "PROMEAT Zavodi";
        RegSetValueExA(hKey, "DisplayName", 0, REG_SZ, (const BYTE*)name, strlen(name) + 1);
        RegSetValueExA(hKey, "DisplayVersion", 0, REG_SZ, (const BYTE*)ver, strlen(ver) + 1);
        RegSetValueExA(hKey, "Publisher", 0, REG_SZ, (const BYTE*)pub, strlen(pub) + 1);
        RegSetValueExA(hKey, "InstallLocation", 0, REG_SZ, (const BYTE*)dest_dir, strlen(dest_dir) + 1);
        RegSetValueExA(hKey, "DisplayIcon", 0, REG_SZ, (const BYTE*)app_exe, strlen(app_exe) + 1);
        RegSetValueExA(hKey, "UninstallString", 0, REG_SZ, (const BYTE*)unins_exe, strlen(unins_exe) + 1);
        RegSetValueExA(hKey, "URLInfoAbout", 0, REG_SZ, (const BYTE*)server_url, strlen(server_url) + 1);
        RegCloseKey(hKey);
    }

    SendMessage(g_hProgress, PBM_SETPOS, 100, 0);
    SetWindowTextA(g_hStatusTxt, "O'rnatish muvaffaqiyatli yakunlandi!");

    // 7. Agar ishga tushirish belgilangan bo'lsa
    if (bLaunch) {
        ShellExecuteA(NULL, "open", app_exe, NULL, dest_dir, SW_SHOWNORMAL);
    }

    MessageBoxA(g_hwnd, 
        "PROMEAT ERP tizimi kompyuteringizga muvaffaqiyatli o'rnatildi!\n\nIsh stolidagi 'PROMEAT ERP' yorlig'i orqali istalgan vaqtda tizimga kirishingiz mumkin.", 
        "O'rnatish yakunlandi", 
        MB_OK | MB_ICONINFORMATION);

    PostMessage(g_hwnd, WM_CLOSE, 0, 0);
    return 0;
}

static LRESULT CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    switch (msg) {
    case WM_CREATE: {
        g_hFontTitle = CreateFontA(18, 0, 0, 0, FW_BOLD, FALSE, FALSE, FALSE, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, DEFAULT_QUALITY, DEFAULT_PITCH, "Segoe UI");
        g_hFontNormal = CreateFontA(14, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, DEFAULT_QUALITY, DEFAULT_PITCH, "Segoe UI");

        // Sarlavha
        HWND hTitle = CreateWindowA("STATIC", "PROMEAT ERP 2.0 - O'rnatish Ustasi", WS_CHILD | WS_VISIBLE, 20, 15, 460, 24, hwnd, NULL, NULL, NULL);
        SendMessage(hTitle, WM_SETFONT, (WPARAM)g_hFontTitle, TRUE);

        HWND hSub = CreateWindowA("STATIC", "Go'sht va Kolbasa Zavodi Boshqaruv Tizimi (1C & Telegram integratsiyasi bilan)", WS_CHILD | WS_VISIBLE, 20, 42, 460, 20, hwnd, NULL, NULL, NULL);
        SendMessage(hSub, WM_SETFONT, (WPARAM)g_hFontNormal, TRUE);

        // O'rnatish papkasi
        HWND hLblDest = CreateWindowA("STATIC", "O'rnatish manzili (Papka):", WS_CHILD | WS_VISIBLE, 20, 75, 200, 18, hwnd, NULL, NULL, NULL);
        SendMessage(hLblDest, WM_SETFONT, (WPARAM)g_hFontNormal, TRUE);

        char default_dest[MAX_PATH];
        char local_app[MAX_PATH];
        if (GetEnvironmentVariableA("LOCALAPPDATA", local_app, MAX_PATH)) {
            snprintf(default_dest, MAX_PATH, "%s\\PromeatERP", local_app);
        } else {
            snprintf(default_dest, MAX_PATH, "C:\\PromeatERP");
        }

        g_hEditDest = CreateWindowExA(WS_EX_CLIENTEDGE, "EDIT", default_dest, WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL, 20, 95, 445, 24, hwnd, (HMENU)IDC_DEST_PATH, NULL, NULL);
        SendMessage(g_hEditDest, WM_SETFONT, (WPARAM)g_hFontNormal, TRUE);

        // Server manzili
        HWND hLblUrl = CreateWindowA("STATIC", "Asosiy Server Manzili (URL):", WS_CHILD | WS_VISIBLE, 20, 130, 250, 18, hwnd, NULL, NULL, NULL);
        SendMessage(hLblUrl, WM_SETFONT, (WPARAM)g_hFontNormal, TRUE);

        g_hEditUrl = CreateWindowExA(WS_EX_CLIENTEDGE, "EDIT", "http://localhost:8080", WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL, 20, 150, 445, 24, hwnd, (HMENU)IDC_SERVER_URL, NULL, NULL);
        SendMessage(g_hEditUrl, WM_SETFONT, (WPARAM)g_hFontNormal, TRUE);

        // Variantlar
        g_hChkDesktop = CreateWindowA("BUTTON", "Ish stolida (Desktop) yorliq yaratish", WS_CHILD | WS_VISIBLE | BS_AUTOCHECKBOX, 20, 188, 400, 20, hwnd, (HMENU)IDC_CHK_DESKTOP, NULL, NULL);
        SendMessage(g_hChkDesktop, WM_SETFONT, (WPARAM)g_hFontNormal, TRUE);
        SendMessage(g_hChkDesktop, BM_SETCHECK, BST_CHECKED, 0);

        g_hChkMenu = CreateWindowA("BUTTON", "Bosh menyuda (Start Menu) dastur papkasini yaratish", WS_CHILD | WS_VISIBLE | BS_AUTOCHECKBOX, 20, 212, 400, 20, hwnd, (HMENU)IDC_CHK_STARTMENU, NULL, NULL);
        SendMessage(g_hChkMenu, WM_SETFONT, (WPARAM)g_hFontNormal, TRUE);
        SendMessage(g_hChkMenu, BM_SETCHECK, BST_CHECKED, 0);

        g_hChkLaunch = CreateWindowA("BUTTON", "O'rnatish yakunlangach dasturni darhol ishga tushirish", WS_CHILD | WS_VISIBLE | BS_AUTOCHECKBOX, 20, 236, 400, 20, hwnd, (HMENU)IDC_CHK_LAUNCH, NULL, NULL);
        SendMessage(g_hChkLaunch, WM_SETFONT, (WPARAM)g_hFontNormal, TRUE);
        SendMessage(g_hChkLaunch, BM_SETCHECK, BST_CHECKED, 0);

        // Progress bar va Status
        g_hStatusTxt = CreateWindowA("STATIC", "O'rnatishga tayyor. Davom etish uchun 'O'rnatish' tugmasini bosing.", WS_CHILD | WS_VISIBLE, 20, 268, 445, 18, hwnd, (HMENU)IDC_STATUS_TXT, NULL, NULL);
        SendMessage(g_hStatusTxt, WM_SETFONT, (WPARAM)g_hFontNormal, TRUE);

        g_hProgress = CreateWindowExA(0, PROGRESS_CLASSA, NULL, WS_CHILD | WS_VISIBLE | PBS_SMOOTH, 20, 290, 445, 18, hwnd, (HMENU)IDC_PROGRESS_BAR, NULL, NULL);
        SendMessage(g_hProgress, PBM_SETRANGE32, 0, 100);
        SendMessage(g_hProgress, PBM_SETPOS, 0, 0);

        // Tugmalar
        g_hBtnInstall = CreateWindowA("BUTTON", "O'rnatish (Install)", WS_CHILD | WS_VISIBLE | BS_DEFPUSHBUTTON, 255, 325, 120, 30, hwnd, (HMENU)IDC_BTN_INSTALL, NULL, NULL);
        SendMessage(g_hBtnInstall, WM_SETFONT, (WPARAM)g_hFontNormal, TRUE);

        g_hBtnCancel = CreateWindowA("BUTTON", "Bekor qilish", WS_CHILD | WS_VISIBLE | BS_PUSHBUTTON, 385, 325, 80, 30, hwnd, (HMENU)IDC_BTN_CANCEL, NULL, NULL);
        SendMessage(g_hBtnCancel, WM_SETFONT, (WPARAM)g_hFontNormal, TRUE);
        break;
    }
    case WM_COMMAND: {
        int id = LOWORD(wParam);
        if (id == IDC_BTN_CANCEL) {
            PostMessage(hwnd, WM_CLOSE, 0, 0);
        } else if (id == IDC_BTN_INSTALL) {
            CreateThread(NULL, 0, InstallThread, NULL, 0, NULL);
        }
        break;
    }
    case WM_DESTROY:
        DeleteObject(g_hFontTitle);
        DeleteObject(g_hFontNormal);
        PostQuitMessage(0);
        break;
    default:
        return DefWindowProcA(hwnd, msg, wParam, lParam);
    }
    return 0;
}

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow) {
    INITCOMMONCONTROLSEX icex;
    icex.dwSize = sizeof(INITCOMMONCONTROLSEX);
    icex.dwICC = ICC_PROGRESS_CLASS | ICC_STANDARD_CLASSES;
    InitCommonControlsEx(&icex);

    WNDCLASSA wc;
    ZeroMemory(&wc, sizeof(wc));
    wc.lpfnWndProc = WndProc;
    wc.hInstance = hInstance;
    wc.lpszClassName = "PromeatInstallerClass";
    wc.hIcon = LoadIconA(hInstance, MAKEINTRESOURCEA(1));
    wc.hCursor = LoadCursorA(NULL, IDC_ARROW);
    wc.hbrBackground = (HBRUSH)(COLOR_BTNFACE + 1);

    RegisterClassA(&wc);

    int w = 500, h = 405;
    int x = (GetSystemMetrics(SM_CXSCREEN) - w) / 2;
    int y = (GetSystemMetrics(SM_CYSCREEN) - h) / 2;

    g_hwnd = CreateWindowExA(WS_EX_APPWINDOW, "PromeatInstallerClass", "PROMEAT ERP 2.0 - O'rnatish", 
        WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX, 
        x, y, w, h, NULL, NULL, hInstance, NULL);

    ShowWindow(g_hwnd, nCmdShow);
    UpdateWindow(g_hwnd);

    MSG msg;
    while (GetMessageA(&msg, NULL, 0, 0)) {
        TranslateMessage(&msg);
        DispatchMessageA(&msg);
    }
    return (int)msg.wParam;
}
