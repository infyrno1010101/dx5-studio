// Windows x64 GUI entry point for the bundled CPython runtime.
// Only forward --self-test. Never pass arbitrary Python options from a shortcut.
typedef unsigned short wide;
__declspec(dllimport) int Py_Main(int, wide **);
__declspec(dllimport) void ExitProcess(unsigned);
__declspec(dllimport) wide *GetCommandLineW(void);
__declspec(dllimport) wide **CommandLineToArgvW(const wide *, int *);
__declspec(dllimport) int lstrcmpW(const wide *, const wide *);
__declspec(dllimport) int MessageBoxW(void *, const wide *, const wide *, unsigned);

void start(void) {
    int count = 0;
    wide **cmd = CommandLineToArgvW(GetCommandLineW(), &count);
    if (!cmd) ExitProcess(1);
    int test = count == 2 && !lstrcmpW(cmd[1], L"--self-test");
    wide *args[] = {cmd[0], L"-I", L"-B", L"-X", L"utf8", L"-m",
                    L"dx5launch", test ? L"--self-test" : 0, 0};
    int code = Py_Main(test ? 8 : 7, args);
    if (code && !test)
        MessageBoxW(0, L"DX5 Studio could not start. Try reinstalling the complete Windows package.",
                    L"DX5 Studio", 0x10);
    ExitProcess(code);
}
