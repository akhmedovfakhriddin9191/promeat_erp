#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>

static void get_app_dir(char* buffer, size_t size) {
    GetModuleFileNameA(NULL, buffer, (DWORD)size);
    char* last_slash = strrchr(buffer, '\\');
    if (last_slash) *last_slash = '\0';
}

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow) {
    char app_dir[MAX_PATH];
    get_app_dir(app_dir, sizeof(app_dir));

    char ini_path[MAX_PATH];
    snprintf(ini_path, sizeof(ini_path), "%s\\config.ini", app_dir);

    int port = GetPrivateProfileIntA("Server", "Port", 8080, ini_path);

    // Portda ishlayotgan jarayonni taskkill orqali xavfsiz to'xtatish
    char kill_cmd[1024];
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

    MessageBoxA(NULL, 
        "PROMEAT ERP lokal serveri muvaffaqiyatli to'xtatildi.\n(Port 8080 bo'shatildi)", 
        "PROMEAT ERP - To'xtatildi", 
        MB_OK | MB_ICONINFORMATION);

    return 0;
}
