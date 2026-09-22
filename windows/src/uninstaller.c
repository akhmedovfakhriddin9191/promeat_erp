#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shlobj.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void get_app_dir(char* buffer, size_t size) {
    GetModuleFileNameA(NULL, buffer, (DWORD)size);
    char* last_slash = strrchr(buffer, '\\');
    if (last_slash) *last_slash = '\0';
}

static void stop_server(int port) {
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
        WaitForSingleObject(pi.hProcess, 3000);
        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
    }
}

static void remove_shortcuts() {
    char path[MAX_PATH];
    
    // 1. Ish stolidagi yorliq
    if (SHGetFolderPathA(NULL, CSIDL_DESKTOPDIRECTORY, NULL, 0, path) == S_OK) {
        char link_path[MAX_PATH];
        snprintf(link_path, sizeof(link_path), "%s\\PROMEAT ERP.lnk", path);
        DeleteFileA(link_path);
    }

    // 2. Bosh menyudagi papka va yorliqlar
    if (SHGetFolderPathA(NULL, CSIDL_PROGRAMS, NULL, 0, path) == S_OK) {
        char menu_dir[MAX_PATH];
        snprintf(menu_dir, sizeof(menu_dir), "%s\\PROMEAT ERP", path);
        
        char link1[MAX_PATH], link2[MAX_PATH], link3[MAX_PATH];
        snprintf(link1, sizeof(link1), "%s\\PROMEAT ERP.lnk", menu_dir);
        snprintf(link2, sizeof(link2), "%s\\PROMEAT ERP To'xtatish.lnk", menu_dir);
        snprintf(link3, sizeof(link3), "%s\\Dasturni o'chirish.lnk", menu_dir);
        DeleteFileA(link1);
        DeleteFileA(link2);
        DeleteFileA(link3);
        RemoveDirectoryA(menu_dir);
    }
}

static void remove_registry_entry() {
    RegDeleteKeyA(HKEY_CURRENT_USER, "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\PromeatERP");
}

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow) {
    int res = MessageBoxA(NULL, 
        "Haqiqatan ham PROMEAT ERP tizimini kompyuterdan to'liq o'chirmoqchimisiz?", 
        "PROMEAT ERP - O'chirishni tasdiqlash", 
        MB_YESNO | MB_ICONQUESTION);

    if (res != IDYES) return 0;

    char app_dir[MAX_PATH];
    get_app_dir(app_dir, sizeof(app_dir));

    char ini_path[MAX_PATH];
    snprintf(ini_path, sizeof(ini_path), "%s\\config.ini", app_dir);
    int port = GetPrivateProfileIntA("Server", "Port", 8080, ini_path);

    // Serverni to'xtatish
    stop_server(port);

    // Yorliqlarni va reestr yozuvini tozalash
    remove_shortcuts();
    remove_registry_entry();

    // Baza nusxasini saqlab qolish
    int keep_db = MessageBoxA(NULL, 
        "Mavjud ma'lumotlar bazasi (erp.db) zahirasini Ish stoliga saqlab qolishni xohlaysizmi?\n(Tavsiya etiladi)", 
        "Ma'lumotlar bazasi zahirasi", 
        MB_YESNO | MB_ICONQUESTION);

    if (keep_db == IDYES) {
        char db_source[MAX_PATH];
        snprintf(db_source, sizeof(db_source), "%s\\app\\data\\erp.db", app_dir);
        
        char desktop_path[MAX_PATH];
        if (SHGetFolderPathA(NULL, CSIDL_DESKTOPDIRECTORY, NULL, 0, desktop_path) == S_OK) {
            char db_dest[MAX_PATH];
            snprintf(db_dest, sizeof(db_dest), "%s\\erp_db_backup.db", desktop_path);
            CopyFileA(db_source, db_dest, FALSE);
        }
    }

    // O'zini va dastur papkasini o'chirish buyrug'i (fondagi kechiktirilgan skript)
    char self_delete_cmd[1024];
    snprintf(self_delete_cmd, sizeof(self_delete_cmd), 
        "cmd.exe /c \"ping 127.0.0.1 -n 2 > nul & rmdir /s /q \\\"%s\\\"\"", 
        app_dir);

    STARTUPINFOA si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESHOWWINDOW;
    si.wShowWindow = SW_HIDE;
    ZeroMemory(&pi, sizeof(pi));

    CreateProcessA(NULL, self_delete_cmd, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, NULL, &si, &pi);

    MessageBoxA(NULL, 
        "PROMEAT ERP dasturi kompyuteringizdan muvaffaqiyatli o'chirildi.", 
        "PROMEAT ERP", 
        MB_OK | MB_ICONINFORMATION);

    return 0;
}
