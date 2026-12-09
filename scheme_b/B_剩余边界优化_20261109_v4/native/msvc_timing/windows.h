#ifndef B4_MINIMAL_WIN32_TIMING_DECLARATIONS_H
#define B4_MINIMAL_WIN32_TIMING_DECLARATIONS_H
/* Project-local declarations of the ONLY two Win32 APIs used by this module.
   The bundled Clang SDK omits unrelated Windows headers. No vendor header is
   edited. ABI: Win64 LARGE_INTEGER8bytes, BOOL32bits, stdcall on Windows.
   https://learn.microsoft.com/windows/win32/api/profileapi/nf-profileapi-queryperformancecounter
   https://learn.microsoft.com/windows/win32/api/winnt/ns-winnt-large_integer */
typedef union _LARGE_INTEGER {
 struct {unsigned long LowPart;long HighPart;} u;
 __int64 QuadPart;
} LARGE_INTEGER;
typedef char b4_large_integer_must_be8[(sizeof(LARGE_INTEGER)==8)?1:-1];
typedef char b4_long_must_be4[(sizeof(long)==4)?1:-1];
typedef char b4_pointer_must_be8[(sizeof(void*)==8)?1:-1];
__declspec(dllimport) int __stdcall QueryPerformanceCounter(LARGE_INTEGER*);
__declspec(dllimport) int __stdcall QueryPerformanceFrequency(LARGE_INTEGER*);
#endif
