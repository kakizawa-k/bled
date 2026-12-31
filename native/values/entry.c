/* C calling convention only. The trace, value stack and interpretable
 * operations live in Bled, compiled to a word object or values.inc. */
#ifndef _WIN32
#define _GNU_SOURCE
#endif
#include "system.h"
#ifdef BLED_NATIVE_WORDS
#include "words.h"
#else
#include <values.inc>
#endif
typedef uint32_t U;
#ifdef BLED_STATIC
#include "single.h"
#define API int
#elif defined(_WIN32)
#define API __declspec(dllexport) int
#else
#define API __attribute__((visibility("default"))) int
#endif
#ifdef _WIN32
API BledV1Begin(const Byte *data,U size,U count,U version){
    _setmode(_fileno(stdout),_O_BINARY);
    _setmode(_fileno(stderr),_O_BINARY);
    w_arguments();
#else
API BledV1Begin(const Byte *data,U size,U count,U version,int argc,const char *const *argv){
    w_arguments(argc,argv);
#endif
    if(!data || size>33554432 || version!=1)w_fault("invalid value table");
    w_init_literals();
    return (int)w_fn_api_Begin(w_imm((const char*)data,size),count,version);
}
API BledV1End(void){
    int rc=(int)wi(w_fn_api_End());
    free(w_argv);w_argv=NULL;w_argc=0;w_dispose();
    fflush(stdout);fflush(stderr);
#ifdef _WIN32
    ExitProcess((UINT)rc);
#endif
    return rc;
}
API BledV1Enter(U a,U b,U c){return (int)wi(w_fn_api_Enter(a,b,c));}
API BledV1Abort(void){return (int)wi(w_fn_api_Abort());}
API BledV1Return(void){return (int)wi(w_fn_api_Return());}
API BledV1Attempt(void){return (int)wi(w_fn_api_Attempt());}
API BledV1Tick(void){return (int)wi(w_fn_api_Tick());}
API BledV1Const(U a){return (int)wi(w_fn_api_Const(a));}
API BledV1Load(U a){return (int)wi(w_fn_api_Load(a));}
API BledV1Store(U a){return (int)wi(w_fn_api_Store(a));}
API BledV1Drop(void){return (int)wi(w_fn_api_Drop());}
API BledV1Array(U a){return (int)wi(w_fn_api_Array(a));}
API BledV1Map(U a){return (int)wi(w_fn_api_Map(a));}
API BledV1At(void){return (int)wi(w_fn_api_At());}
API BledV1Binary(U a){return (int)wi(w_fn_api_Binary(a));}
API BledV1Unary(U a){return (int)wi(w_fn_api_Unary(a));}
API BledV1Host(U a,U b){return (int)wi(w_fn_api_Host(a,b));}
API BledV1False(void){return (int)wi(w_fn_api_False());}
API BledV1And(void){return (int)wi(w_fn_api_And());}
API BledV1Or(void){return (int)wi(w_fn_api_Or());}
API BledV1Bool(void){return (int)wi(w_fn_api_Bool());}
API BledV1Snapshot(U a){return (int)wi(w_fn_api_Snapshot(a));}
API BledV1Next(U a){return (int)wi(w_fn_api_Next(a));}
