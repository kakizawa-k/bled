/* Fixed host surface for the Bled value runtime. No raw addresses
 * cross this boundary. Source-generated operations use indices and
 * byte counts. State belongs to the command's single execution thread. */
#pragma once
#include <stdio.h>
#include <stdint.h>
#include <inttypes.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#include <errno.h>
#include <limits.h>
#ifdef _WIN32
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <io.h>
#include <fcntl.h>
#else
#include <sys/stat.h>
#include <dirent.h>
#include <unistd.h>
#include <fcntl.h>
#endif
typedef uint64_t W;
typedef unsigned char Byte;
static int64_t wi(W v){ int64_t x; memcpy(&x,&v,8); return x; }
static void w_finish(int status){
    fflush(stdout);fflush(stderr);
#ifdef _WIN32
    ExitProcess((UINT)status);
#else
    exit(status);
#endif
}
static void w_fault(const char *reason){
    fprintf(stderr,"bledc: %s\n",reason);
    w_finish(2);
}
static W wd(W a,W b,int rem){
    int64_t x=wi(a),y=wi(b);
    if(!y || (x==INT64_MIN && y==-1))w_fault("word division outside range");
    return (W)(rem?x%y:x/y);
}
static W ws(W a,W b,int right){
    if(b>=64)w_fault("word shift outside range");
    return right?a>>b:a<<b;
}
typedef struct { Byte *p; W length,link; int ro; } WBlock;
static WBlock *w_tab;
static W w_head=0,w_top=1,w_count=0,w_used=0;
static W w_stat[128];
#define W_LIMIT UINT64_C(268435456)
static inline WBlock *w_block(W i){
    if(i==0 || i>=w_top || !w_tab[i].p)w_fault("invalid word block");
    return w_tab+(size_t)i;
}
static inline Byte *w_span(W i,W offset,W n,int write){
    WBlock *b=w_block(i);
    if((write && b->ro) || offset>b->length || n>b->length-offset)w_fault("invalid word memory span");
    return b->p+(size_t)offset;
}
static W w_register(Byte *p,W n,int constant){
    if(!p)w_fault("word allocation failed");
    W i=w_head;
    if(i)w_head=w_tab[i].link;
    else {
        if(w_top>=w_count){
            W count=w_count?w_count*2:4096;
            if(count>16777216)w_fault("word handle limit");
            WBlock *table=(WBlock*)realloc(w_tab,(size_t)count*sizeof(WBlock));
            if(!table)w_fault("word table allocation failed");
            w_count=count;w_tab=table;
        }
        i=w_top++;
    }
    WBlock *b=w_tab+(size_t)i;
    b->p=p;b->length=n;b->link=0;b->ro=constant;w_used+=n;
    return i;
}
static W w_imm(const char *p,W n){return w_register((Byte*)p,n,1);}
static W sys_new(W n){
    if(n>W_LIMIT)w_fault("word allocation exceeds limit");
    return w_register((Byte*)calloc((size_t)n+1,1),n,0);
}
static W sys_free(W i){
    WBlock *b=w_block(i);if(b->ro)w_fault("immutable word block");
    free(b->p);b->p=NULL;w_used-=b->length;b->link=w_head;w_head=i;
    return 0;
}
static W sys_resize(W i,W n){
    WBlock *b=w_block(i);
    if(b->ro || n>W_LIMIT)w_fault("invalid word resize");
    Byte *p=(Byte*)realloc(b->p,(size_t)n+1);
    if(!p)w_fault("word resize failed");
    if(n>b->length)memset(p+(size_t)b->length,0,(size_t)(n-b->length));
    p[n]=0;w_used=w_used-b->length+n;b->p=p;b->length=n;
    return i;
}
static inline W sys_len(W i){return w_block(i)->length;}
static inline W sys_get(W i,W at){
    if(at>=W_LIMIT/8)w_fault("word index overflow");
    W v;memcpy(&v,w_span(i,at*8,8,0),8);return v;
}
static inline W sys_put(W i,W at,W v){
    if(at>=W_LIMIT/8)w_fault("word index overflow");
    memcpy(w_span(i,at*8,8,1),&v,8);return 0;
}
static inline W sys_byte(W i,W at){return *w_span(i,at,1,0);}
static inline W sys_store(W i,W at,W v){
    if(v>255)w_fault("word byte overflow");
    *w_span(i,at,1,1)=(Byte)v;return 0;
}
static W sys_fill(W i,W at,W n,W v){
    if(v>255)w_fault("word fill overflow");
    memset(w_span(i,at,n,1),(int)v,(size_t)n);return 0;
}
static W sys_move(W i,W at,W j,W off,W n){
    memmove(w_span(i,at,n,1),w_span(j,off,n,0),(size_t)n);return 0;
}
static W sys_find(W i,W at,W n,W v,W reverse){
    if(v>255)w_fault("word search overflow");
    const Byte *p=w_span(i,at,n,0);
    if(reverse){while(n){--n;if(p[n]==v)return n;}return UINT64_MAX;}
    const Byte *hit=(const Byte*)memchr(p,(int)v,(size_t)n);
    return hit?(W)(hit-p):UINT64_MAX;
}
static W sys_compare(W i,W at,W j,W off,W n){
    int d=memcmp(w_span(i,at,n,0),w_span(j,off,n,0),(size_t)n);
    return d==0?0:(d<0?UINT64_MAX:1);
}
static inline W sys_state(W n){
    if(n>=128)w_fault("word state index");
    return w_stat[n];
}
static inline W sys_set(W n,W v){
    if(n>=128)w_fault("word state index");
    w_stat[n]=v;return 0;
}
static W sys_emit(W channel,W id,W from,W n){
    FILE *f=channel?stderr:stdout;
    if(fwrite(w_span(id,from,n,0),1,(size_t)n,f)!=(size_t)n)w_fault("output error");
    return 0;
}
static W sys_die(W reason){
    if(reason){fputs("bledc: ",stderr);sys_emit(1,reason,0,sys_len(reason));fputc('\n',stderr);}
    w_finish(2);return 0;
}
static void w_dispose(void){
    for(W i=1;i<w_top;++i)if(!w_tab[i].ro)free(w_tab[i].p);
    free(w_tab);w_tab=NULL;w_top=1;w_count=0;w_head=0;w_used=0;
    memset(w_stat,0,sizeof(w_stat));
}

// Platform conversion of the host's binary64 arithmetic and decimal text.
// The Bled code selects the spelling and rejects invalid syntax itself.
static double w_real(W x){double d;memcpy(&d,&x,8);return d;}
static W w_bits(double d){
    W x;if(!isfinite(d))w_fault("non-finite real");memcpy(&x,&d,8);return x;
}
static W sys_number(W id,W offset,W n){
    if(!n || n>33554432)w_fault("invalid decimal length");
    const Byte *s=w_span(id,offset,n,0);
    char *tmp=(char*)malloc((size_t)n+1);
    if(!tmp)w_fault("decimal allocation");
    memcpy(tmp,s,(size_t)n);tmp[n]=0;char *end=NULL;
    errno=0;double d=strtod(tmp,&end);
    /* Inf can occur while testing a rounded spelling of DBL_MAX. */
    int invalid=end!=tmp+n || (errno==ERANGE && d==0.0) || !isfinite(d);
    free(tmp);return invalid?UINT64_MAX:w_bits(d);
}
static W sys_double(W bits,W precision){
    if(precision>16)w_fault("decimal precision");
    char out[64];int n=snprintf(out,sizeof(out),"%.*e",(int)precision,w_real(bits));
    if(n<=0 || n>=(int)sizeof(out))w_fault("decimal formatting");
    W h=sys_new((W)n);memcpy(w_span(h,0,(W)n,1),out,(size_t)n);return h;
}
static W sys_math(W op,W a,W b){
    double x=w_real(a),y=w_real(b);
    if(op==43)return w_bits(x+y);
    if(op==45)return w_bits(x-y);
    if(op==42)return w_bits(x*y);
    if(op==47 && y!=0.0)return w_bits(x/y);
    if(op==60)return x<y;
    w_fault("invalid float operation");return 0;
}
static W sys_cast(W mode,W x){
    if(!mode)return w_bits((double)wi(x));
    if(mode==1)return (W)(w_real(x)!=0.0);
    w_fault("unknown number conversion");return 0;
}
