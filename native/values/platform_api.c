/* Small operating-system boundary for the Bled compiler. All value
 * operations including error handling and the evaluation stack are
 * compiled directly from values/src by the Bled code generator. */
#ifndef _WIN32
#define _GNU_SOURCE
#endif
#include "system.h"
#ifdef _WIN32
#define BLED_PLATFORM_API __declspec(dllexport)
#else
#define BLED_PLATFORM_API __attribute__((visibility("default")))
#endif
#include "words.h"
static int started;
#ifdef _WIN32
BLED_PLATFORM_API W BledWord_open(const Byte *pool,uint32_t n,uint32_t count,uint32_t version){
    _setmode(_fileno(stdout),_O_BINARY);
    _setmode(_fileno(stderr),_O_BINARY);
    w_arguments();
#else
BLED_PLATFORM_API W BledWord_open(const Byte *pool,uint32_t n,uint32_t count,uint32_t version,
                                  int argc,const char *const *argv){
    w_arguments(argc,argv);
#endif
    if(started || !pool || n>33554432 || count>1048576 || version!=1)
        w_fault("invalid Bled program or system ABI");
    started=1;
    return w_imm((const char*)pool,n);
}
BLED_PLATFORM_API int BledWord_close(W value){
    if(!started || !w_native_loaded) w_fault("missing Bled program or values");
    int rc=(int)wi(value);
    free(w_argv);w_argv=NULL;w_argc=0;
    w_dispose();
    fflush(stdout);fflush(stderr);
#ifdef _WIN32
    ExitProcess((UINT)rc);
#endif
    return rc;
}
