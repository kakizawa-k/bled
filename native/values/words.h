/* C ABI for Bled-compiled word functions. Only the generated initializer
 * passes a constant address. Word programs receive checked handles. */
#pragma once
#ifndef BLED_PLATFORM_API
#define BLED_PLATFORM_API
#define BLED_WITH_STATIC_VALUES
#endif
#ifdef BLED_WITH_STATIC_VALUES
extern W BledWordInit(void);
extern W w_fn_api_Begin(W a,W b,W c);
extern W w_fn_api_End(void);
extern W w_fn_api_Enter(W a,W b,W c);
extern W w_fn_api_Abort(void);
extern W w_fn_api_Return(void);
extern W w_fn_api_Attempt(void);
extern W w_fn_api_Tick(void);
extern W w_fn_api_Const(W a);
extern W w_fn_api_Load(W a);
extern W w_fn_api_Store(W a);
extern W w_fn_api_Drop(void);
extern W w_fn_api_Array(W a);
extern W w_fn_api_Map(W a);
extern W w_fn_api_At(void);
extern W w_fn_api_Binary(W a);
extern W w_fn_api_Unary(W a);
extern W w_fn_api_Host(W a,W b);
extern W w_fn_api_False(void);
extern W w_fn_api_And(void);
extern W w_fn_api_Or(void);
extern W w_fn_api_Bool(void);
extern W w_fn_api_Snapshot(W a);
extern W w_fn_api_Next(W a);

#endif
static W w_native_count;
static W w_native_constants[4096];
static int w_native_loaded;
static W w_native_u32(const Byte *p){
    return (W)p[0] | (W)p[1]<<8 | (W)p[2]<<16 | (W)p[3]<<24;
}
BLED_PLATFORM_API W BledWord_load(const Byte *p,W n){
    if(!p || n<4 || n>16777216 || w_native_loaded) w_fault("word object: invalid literal span");
    W count=w_native_u32(p),at=4;
    if(count>4096) w_fault("word object: string count");
    for(W i=0;i<count;i++){
        if(n-at<4) w_fault("word object: missing length");
        W length=w_native_u32(p+at); at+=4;
        if(length>3499 || length>n-at) w_fault("word object: invalid length");
        w_native_constants[i]=w_imm((const char*)p+at,length);
        at+=length;
    }
    if(at!=n) w_fault("word object: extra literal bytes");
    w_native_count=count; w_native_loaded=1; return count;
}
BLED_PLATFORM_API W BledWord_literal(W id){
    if(!w_native_loaded || id>=w_native_count) w_fault("word object: literal index");
    return w_native_constants[id];
}
BLED_PLATFORM_API W BledWord_fault(W reason){
    w_fault(reason==1?"word division outside range":"word shift outside range");
    return 0;
}
#ifdef BLED_WITH_STATIC_VALUES
static void w_init_literals(void){
    W count=BledWordInit();
    if(!w_native_loaded || count!=w_native_count) w_fault("word object: missing literal table");
}

#endif
BLED_PLATFORM_API W BledWord_sys_new(W a){ return sys_new(a); }
BLED_PLATFORM_API W BledWord_sys_free(W a){ return sys_free(a); }
BLED_PLATFORM_API W BledWord_sys_resize(W a,W b){ return sys_resize(a,b); }
BLED_PLATFORM_API W BledWord_sys_len(W a){ return sys_len(a); }
BLED_PLATFORM_API W BledWord_sys_get(W a,W b){ return sys_get(a,b); }
BLED_PLATFORM_API W BledWord_sys_put(W a,W b,W c){ return sys_put(a,b,c); }
BLED_PLATFORM_API W BledWord_sys_byte(W a,W b){ return sys_byte(a,b); }
BLED_PLATFORM_API W BledWord_sys_store(W a,W b,W c){ return sys_store(a,b,c); }
BLED_PLATFORM_API W BledWord_sys_fill(W a,W b,W c,W d){ return sys_fill(a,b,c,d); }
BLED_PLATFORM_API W BledWord_sys_move(W a,W b,W c,W d,W e){ return sys_move(a,b,c,d,e); }
BLED_PLATFORM_API W BledWord_sys_find(W a,W b,W c,W d,W e){ return sys_find(a,b,c,d,e); }
BLED_PLATFORM_API W BledWord_sys_compare(W a,W b,W c,W d,W e){ return sys_compare(a,b,c,d,e); }
BLED_PLATFORM_API W BledWord_sys_state(W a){ return sys_state(a); }
BLED_PLATFORM_API W BledWord_sys_set(W a,W b){ return sys_set(a,b); }
BLED_PLATFORM_API W BledWord_sys_die(W a){ return sys_die(a); }
BLED_PLATFORM_API W BledWord_sys_emit(W a,W b,W c,W d){ return sys_emit(a,b,c,d); }
BLED_PLATFORM_API W BledWord_sys_number(W a,W b,W c){ return sys_number(a,b,c); }
BLED_PLATFORM_API W BledWord_sys_double(W a,W b){ return sys_double(a,b); }
BLED_PLATFORM_API W BledWord_sys_math(W a,W b,W c){ return sys_math(a,b,c); }
BLED_PLATFORM_API W BledWord_sys_cast(W a,W b){ return sys_cast(a,b); }
BLED_PLATFORM_API W BledWord_sys_open(W a,W b){ return sys_open(a,b); }
BLED_PLATFORM_API W BledWord_sys_create(W a,W b,W c,W d){ return sys_create(a,b,c,d); }
BLED_PLATFORM_API W BledWord_sys_dir(W a,W b){ return sys_dir(a,b); }
BLED_PLATFORM_API W BledWord_sys_file(W a,W b,W c){ return sys_file(a,b,c); }
BLED_PLATFORM_API W BledWord_sys_memory(W a){ return sys_memory(a); }
BLED_PLATFORM_API W BledWord_sys_arg(W a){ return sys_arg(a); }
BLED_PLATFORM_API W BledWord_sys_count(void){ return sys_count(); }