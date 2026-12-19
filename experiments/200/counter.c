#define WIN32_LEAN_AND_MEAN
#include <windows.h>

// JNI jlong with no Java arguments. Native Windows x64 calling convention.
__declspec(dllexport) long long __stdcall Java_chronon_live_Scope_cycles(void *env, void *type) {
    ULONG64 value=0;
    return QueryThreadCycleTime(GetCurrentThread(), &value) ? (long long)value : -1;
}
