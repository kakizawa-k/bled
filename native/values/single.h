/* Statically linked ABI. The signatures must also match entry.c. */
#pragma once
#include <stdint.h>
#ifdef _WIN32
int BledV1Begin(const unsigned char *,uint32_t,uint32_t,uint32_t);
#else
int BledV1Begin(const unsigned char *,uint32_t,uint32_t,uint32_t,int,const char *const *);
#endif
int BledV1End(void);
int BledV1Enter(uint32_t,uint32_t,uint32_t);
int BledV1Abort(void);
int BledV1Return(void);
int BledV1Attempt(void);
int BledV1Tick(void);
int BledV1Const(uint32_t);
int BledV1Load(uint32_t);
int BledV1Store(uint32_t);
int BledV1Drop(void);
int BledV1Array(uint32_t);
int BledV1Map(uint32_t);
int BledV1At(void);
int BledV1Binary(uint32_t);
int BledV1Unary(uint32_t);
int BledV1Host(uint32_t,uint32_t);
int BledV1False(void);
int BledV1And(void);
int BledV1Or(void);
int BledV1Bool(void);
int BledV1Snapshot(uint32_t);
int BledV1Next(uint32_t);
