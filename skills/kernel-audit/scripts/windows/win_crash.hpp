// Windows crash reporter for probes: on an access violation, integer division by zero, stack overflow or illegal
// instruction, print the exception code, the faulting module+offset with the nearest exported symbol, and the call
// stack (DbgHelp, no PDB needed: exported names of the library DLLs are usually enough to locate the fault).
// Include once in a probe (header-only, installs itself before main); does nothing on other platforms.  Link
// dbghelp.lib.  An access violation reading 0xffffffffffffffff is how Windows reports a general-protection fault, e.g.
// a 16-byte aligned load from an 8-byte aligned address (see references/debugging.md).
#pragma once
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <dbghelp.h>
#include <cstdio>
namespace probe_crash {
inline void describe(void* addr)
{
    HMODULE mod = nullptr; char name[MAX_PATH] = "?";
    if (GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, (LPCSTR)addr, &mod))
        GetModuleFileNameA(mod, name, MAX_PATH);
    const char* base = strrchr(name, '\\'); base = base ? base + 1 : name;
    char buf[sizeof(SYMBOL_INFO) + 512]; auto* si = (SYMBOL_INFO*)buf; si->SizeOfStruct = sizeof(SYMBOL_INFO); si->MaxNameLen = 511;
    DWORD64 disp = 0;
    if (SymFromAddr(GetCurrentProcess(), (DWORD64)addr, &disp, si))
        fprintf(stderr, "  %s+0x%llx  %s+0x%llx\n", base, (unsigned long long)((char*)addr - (char*)mod), si->Name, (unsigned long long)disp);
    else
        fprintf(stderr, "  %s+0x%llx\n", base, (unsigned long long)((char*)addr - (char*)mod));
}
inline LONG WINAPI handler(EXCEPTION_POINTERS* ep)
{
    auto code = ep->ExceptionRecord->ExceptionCode;
    if (code != EXCEPTION_ACCESS_VIOLATION && code != EXCEPTION_INT_DIVIDE_BY_ZERO && code != EXCEPTION_STACK_OVERFLOW &&
        code != EXCEPTION_ILLEGAL_INSTRUCTION) return EXCEPTION_CONTINUE_SEARCH;
    fprintf(stderr, "CRASH code=0x%08lx at:\n", (unsigned long)code);
    describe(ep->ExceptionRecord->ExceptionAddress);
    if (code == EXCEPTION_ACCESS_VIOLATION)
        fprintf(stderr, "  access %s address 0x%llx\n", ep->ExceptionRecord->ExceptionInformation[0] ? "write" : "read",
                (unsigned long long)ep->ExceptionRecord->ExceptionInformation[1]);
    fprintf(stderr, "stack:\n");
    CONTEXT ctx = *ep->ContextRecord; STACKFRAME64 sf{}; sf.AddrPC.Offset = ctx.Rip; sf.AddrPC.Mode = AddrModeFlat;
    sf.AddrFrame.Offset = ctx.Rbp; sf.AddrFrame.Mode = AddrModeFlat; sf.AddrStack.Offset = ctx.Rsp; sf.AddrStack.Mode = AddrModeFlat;
    for (int i = 0; i < 40 && StackWalk64(IMAGE_FILE_MACHINE_AMD64, GetCurrentProcess(), GetCurrentThread(), &sf, &ctx, nullptr,
                                          SymFunctionTableAccess64, SymGetModuleBase64, nullptr); i++) {
        if (!sf.AddrPC.Offset) break;
        describe((void*)sf.AddrPC.Offset);
    }
    fflush(stderr);
    return EXCEPTION_CONTINUE_SEARCH;
}
struct installer {
    installer()
    {
        SymSetOptions(SYMOPT_UNDNAME | SYMOPT_DEFERRED_LOADS | SYMOPT_PUBLICS_ONLY);
        SymInitialize(GetCurrentProcess(), nullptr, TRUE);
        AddVectoredExceptionHandler(1, handler);
    }
};
inline installer install_once;
}  // namespace probe_crash
#endif
